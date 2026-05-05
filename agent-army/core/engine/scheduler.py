"""
调度引擎 - SDLC 流程编排、状态机驱动、超时检测、自动催办
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from models.protocol import (
    Message, MessageType, Task, TaskState, AgentRole,
    SDLC_PHASES, GATE_PHASES
)
from engine.bus import MessageBus
from engine.state_store import StateStore


class Scheduler:
    """SDLC 调度引擎"""

    def __init__(self):
        self.bus = MessageBus()
        self.store = StateStore()
        self.phase_idx = 0
        self.project_id = ""

    def create_project(self, requirement: str) -> str:
        """创建新项目，生成第一个调研任务"""
        project_id = f"proj_{datetime.now().strftime('%m%d_%H%M')}"
        self.project_id = project_id
        self.store.create_project(project_id, "CMDB资产管理系统", requirement)

        # 创建第一个任务：市场调研
        phase_name, agent, timeout_hours = SDLC_PHASES[0]
        task = self._spawn_task(
            title=f"阶段{self.phase_idx+1}: {phase_name}",
            description=requirement,
            phase=phase_name,
            assignee=agent,
            timeout_hours=timeout_hours,
        )

        # 发送任务分派消息
        msg = Message(
            msg_type=MessageType.TASK_ASSIGN,
            from_agent=AgentRole.COMMANDER,
            to_agent=agent,
            task_id=task.task_id,
            phase=phase_name,
            payload={
                "title": task.title,
                "description": task.description,
                "requirement": requirement,
                "deliverable_template": self._get_deliverable_template(phase_name),
            },
            deadline=task.deadline,
        )
        self.bus.send(msg)
        self.store.archive_message(msg)

        return project_id

    def _spawn_task(self, title: str, description: str, phase: str,
                    assignee: AgentRole, timeout_hours: int) -> Task:
        deadline = (datetime.now() + timedelta(hours=timeout_hours)).isoformat()
        task = Task(
            title=title,
            description=description,
            phase=phase,
            assignee=assignee,
            state=TaskState.ASSIGNED,
            deadline=deadline,
        )
        task.transition(TaskState.ASSIGNED, f"总管分派给 {assignee.value}")
        self.store.save_task(task)
        return task

    def _get_deliverable_template(self, phase: str) -> str:
        templates = {
            "调研": "market_report_v1.md",
            "PRD": "PRD_v1.md",
            "架构": "architecture_design_v1.md",
            "安全": "security_design_v1.md",
            "数据": "data_model_v1.md + migration_v1.sql",
            "开发": "完整可运行代码 + 单元测试 + API文档",
            "测试": "测试报告 + Bug清单 + 质量结论",
            "部署": "docker-compose.yml + 部署手册 + 监控配置",
        }
        return templates.get(phase, "请按角色说明交付")

    def tick(self) -> list[str]:
        """主循环 tick：检查所有任务状态，返回需要执行的动作描述"""
        actions = []
        tasks = self.store.list_tasks()

        for task in tasks:
            # 1. 检查超时
            if task.state in (TaskState.ASSIGNED, TaskState.ACKED, TaskState.IN_PROGRESS):
                if task.is_overdue():
                    actions.append(self._handle_timeout(task))

            # 2. 检查阻塞
            if task.state == TaskState.BLOCKED:
                actions.append(f"任务 {task.task_id} 已阻塞: {task.block_reason}")

            # 3. 检查已完成交付的任务，决定是否流转
            if task.state == TaskState.DELIVERED:
                action = self._handle_delivered(task)
                if action:
                    actions.append(action)

            # 4. 检查已打回的任务，触发修复流
            if task.state == TaskState.REJECTED:
                actions.append(self._handle_rejected(task))

            # 5. 检查已通过的任务，进入下一阶段
            if task.state == TaskState.APPROVED:
                action = self._handle_approved(task)
                if action:
                    actions.append(action)

        return actions

    def _handle_timeout(self, task: Task) -> str:
        """超时处理：发送催办消息"""
        remaining = task.remaining_hours()
        if remaining < -2 and task.retry_count >= task.max_retries:
            # 超时太久且重试次数用完，升级
            task.transition(TaskState.ESCALATED, "超时且重试次数已满")
            self.store.save_task(task)
            msg = Message(
                msg_type=MessageType.ESCALATE,
                from_agent=AgentRole.COMMANDER,
                to_agent=AgentRole.COMMANDER,
                task_id=task.task_id,
                phase=task.phase,
                payload={
                    "reason": f"任务 {task.task_id} 超时 {abs(remaining):.1f} 小时，已触发升级",
                    "assignee": task.assignee.value,
                },
                priority=3,
            )
            self.bus.send(msg)
            return f"升级: {task.task_id} 超时严重"
        else:
            # 发送催办
            msg = Message(
                msg_type=MessageType.TIMEOUT_ALERT,
                from_agent=AgentRole.COMMANDER,
                to_agent=task.assignee,
                task_id=task.task_id,
                phase=task.phase,
                payload={
                    "overdue_hours": abs(remaining),
                    "retry_count": task.retry_count,
                    "max_retries": task.max_retries,
                    "message": f"任务已超时 {abs(remaining):.1f} 小时，请尽快完成或报告阻塞原因。",
                },
                priority=2,
            )
            self.bus.send(msg)
            return f"催办: {task.task_id} 已超时 {abs(remaining):.1f}h"

    def _handle_delivered(self, task: Task) -> Optional[str]:
        """处理已交付任务"""
        if task.phase in GATE_PHASES:
            # 关键节点：进入审核状态，等待用户或审核Agent确认
            task.transition(TaskState.IN_REVIEW, "交付物已提交，进入审核")
            self.store.save_task(task)

            # 发送评审请求
            review_msg = Message(
                msg_type=MessageType.REVIEW_REQUEST,
                from_agent=AgentRole.COMMANDER,
                to_agent=AgentRole.COMMANDER,  # 总管自己收，再转发给用户
                task_id=task.task_id,
                phase=task.phase,
                payload={
                    "title": f"{task.phase} 审核请求",
                    "description": f"{task.assignee.value} 已完成 {task.phase} 阶段，请评审交付物。",
                    "deliverable_path": task.deliverable_path,
                    "gate": True,
                },
                priority=2,
            )
            self.bus.send(review_msg)
            return f"审核: {task.task_id} {task.phase} 待评审"
        else:
            # 非关键节点：自动通过
            task.transition(TaskState.APPROVED, "非关键节点，自动通过")
            self.store.save_task(task)
            return f"自动通过: {task.task_id} {task.phase}"

    def _handle_rejected(self, task: Task) -> str:
        """处理打回任务：重新分派给原 Agent 或上游 Agent"""
        task.retry_count += 1
        if task.retry_count > task.max_retries:
            task.transition(TaskState.FAILED, f"重试次数已超过上限({task.max_retries})")
            self.store.save_task(task)
            return f"失败: {task.task_id} 重试次数已用完"

        # 打回到上一个阶段的负责人
        # 简化逻辑：直接重新分派给原来的 assignee，附上 reject_reason
        task.transition(TaskState.ASSIGNED, f"被打回，第{task.retry_count}次重试")
        self.store.save_task(task)

        retry_msg = Message(
            msg_type=MessageType.RETRY,
            from_agent=AgentRole.COMMANDER,
            to_agent=task.assignee,
            task_id=task.task_id,
            phase=task.phase,
            payload={
                "reject_reason": task.reject_reason,
                "retry_count": task.retry_count,
                "max_retries": task.max_retries,
                "instruction": f"请根据打回原因修改后重新提交。打回原因: {task.reject_reason}",
            },
            priority=2,
        )
        self.bus.send(retry_msg)
        return f"打回修复: {task.task_id} 第{task.retry_count}次重试 -> {task.assignee.value}"

    def _handle_approved(self, task: Task) -> Optional[str]:
        """处理已通过任务，流转到下一阶段"""
        # 检查是否还有下一阶段
        phase_names = [p[0] for p in SDLC_PHASES]
        try:
            idx = phase_names.index(task.phase)
        except ValueError:
            return None

        # 先将当前任务标记为 DONE，避免重复处理
        task.transition(TaskState.DONE, "阶段已完成，流转至下一阶段")
        self.store.save_task(task)

        if idx >= len(SDLC_PHASES) - 1:
            # 最后一个阶段，项目完成
            self.store.update_project_phase(
                self.project_id, "完成", "项目全部阶段已完成"
            )
            return f"项目完成: {self.project_id}"

        # 启动下一阶段
        next_phase, next_agent, timeout_hours = SDLC_PHASES[idx + 1]
        next_task = self._spawn_task(
            title=f"阶段{idx+2}: {next_phase}",
            description=task.description,
            phase=next_phase,
            assignee=next_agent,
            timeout_hours=timeout_hours,
        )

        # 复用前一阶段的交付物作为输入
        prev_deliverable = task.deliverable_path or ""

        msg = Message(
            msg_type=MessageType.TASK_ASSIGN,
            from_agent=AgentRole.COMMANDER,
            to_agent=next_agent,
            task_id=next_task.task_id,
            phase=next_phase,
            payload={
                "title": next_task.title,
                "description": next_task.description,
                "previous_phase": task.phase,
                "previous_deliverable": prev_deliverable,
                "deliverable_template": self._get_deliverable_template(next_phase),
            },
            deadline=next_task.deadline,
        )
        self.bus.send(msg)
        self.store.archive_message(msg)
        self.store.update_project_phase(self.project_id, next_phase)

        return f"流转: {task.phase} → {next_phase} ({next_agent.value})"

    def on_user_review(self, task_id: str, approved: bool, reason: str = "") -> str:
        """用户审核回调"""
        task = self.store.get_task(task_id)
        if not task:
            return f"任务不存在: {task_id}"

        if approved:
            task.transition(TaskState.APPROVED, f"用户审核通过: {reason}")
            self.store.save_task(task)
            return f"用户确认通过: {task_id}"
        else:
            task.transition(TaskState.REJECTED, f"用户打回: {reason}")
            task.reject_reason = reason
            self.store.save_task(task)
            return f"用户打回: {task_id} - {reason}"

    def on_agent_report(self, msg: Message) -> str:
        """处理 Agent 汇报消息"""
        task = self.store.get_task(msg.task_id) if msg.task_id else None

        if msg.msg_type == MessageType.TASK_ACK and task:
            task.transition(TaskState.ACKED, f"{msg.from_agent.value} 已确认接收")
            self.store.save_task(task)
            return f"ACK: {msg.from_agent.value} 确认任务 {msg.task_id}"

        elif msg.msg_type == MessageType.STATUS_REPORT and task:
            progress = msg.payload.get("progress", 0)
            if progress >= 100:
                task.transition(TaskState.DELIVERED, "Agent 报告已完成")
                task.deliverable_path = msg.payload.get("deliverable_path")
            else:
                task.transition(TaskState.IN_PROGRESS, f"进度 {progress}%")
            self.store.save_task(task)
            return f"状态: {msg.from_agent.value} {msg.task_id} 进度 {progress}%"

        elif msg.msg_type == MessageType.BLOCKED and task:
            task.transition(TaskState.BLOCKED, msg.payload.get("reason", "未知阻塞"))
            task.block_reason = msg.payload.get("reason")
            self.store.save_task(task)
            return f"阻塞: {msg.from_agent.value} {msg.task_id} - {task.block_reason}"

        elif msg.msg_type == MessageType.REVIEW_REJECT and task:
            task.transition(TaskState.REJECTED, msg.payload.get("reason", "审核打回"))
            task.reject_reason = msg.payload.get("reason")
            self.store.save_task(task)
            return f"打回: {msg.from_agent.value} 打回 {msg.task_id}"

        elif msg.msg_type == MessageType.REVIEW_APPROVE and task:
            task.transition(TaskState.APPROVED, "审核通过")
            self.store.save_task(task)
            return f"通过: {msg.from_agent.value} 通过 {msg.task_id}"

        return f"未处理消息: {msg.msg_type.value}"

    def get_dashboard(self) -> dict:
        """获取项目看板数据"""
        tasks = self.store.list_tasks()
        states = {}
        for t in tasks:
            states[t.state.value] = states.get(t.state.value, 0) + 1

        active = [t for t in tasks if t.state in (
            TaskState.ASSIGNED, TaskState.ACKED, TaskState.IN_PROGRESS
        )]
        overdue = [t for t in active if t.is_overdue()]
        blocked = self.store.list_tasks(state=TaskState.BLOCKED)

        return {
            "project_id": self.project_id,
            "total_tasks": len(tasks),
            "state_distribution": states,
            "active_tasks": len(active),
            "overdue_tasks": len(overdue),
            "blocked_tasks": len(blocked),
            "current_phase": self.store.get_active_project().get("current_phase", "N/A"),
        }
