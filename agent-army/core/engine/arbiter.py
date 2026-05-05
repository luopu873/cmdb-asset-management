"""
冲突仲裁与修复引擎 - 处理 Agent 间冲突、失败重试、自动恢复
"""
from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).parent.parent))

from models.protocol import Message, MessageType, Task, TaskState, AgentRole, REJECT_AUTHORITY
from engine.bus import MessageBus
from engine.state_store import StateStore


class Arbiter:
    """冲突仲裁与修复引擎"""

    def __init__(self):
        self.bus = MessageBus()
        self.store = StateStore()

    # ---------- 冲突仲裁 ----------

    def arbitrate_reject(self, msg: Message) -> str:
        """
        处理打回仲裁：验证打回权限，决定回退路径
        """
        task = self.store.get_task(msg.task_id) if msg.task_id else None
        if not task:
            return f"仲裁失败：任务不存在 {msg.task_id}"

        rejector = msg.from_agent
        target_phase = task.phase

        # 检查打回权限
        allowed_phases = REJECT_AUTHORITY.get(rejector, set())
        if target_phase not in allowed_phases:
            return (
                f"仲裁否决：{rejector.value} 无权打回 {target_phase} 阶段。"
                f"允许打回：{allowed_phases}"
            )

        # 记录打回
        task.transition(TaskState.REJECTED, f"{rejector.value} 打回: {msg.payload.get('reason')}")
        task.reject_reason = msg.payload.get("reason", "未说明原因")
        self.store.save_task(task)

        # 发送通知给被打回的 Agent
        notice = Message(
            msg_type=MessageType.REVIEW_REJECT,
            from_agent=AgentRole.COMMANDER,
            to_agent=task.assignee,
            task_id=task.task_id,
            phase=task.phase,
            payload={
                "rejector": rejector.value,
                "reason": task.reject_reason,
                "original_deliverable": task.deliverable_path,
                "instruction": "请根据打回原因修改后重新提交。",
            },
            priority=2,
        )
        self.bus.send(notice)

        return f"仲裁通过：{rejector.value} 打回 {task.assignee.value} 的 {target_phase}，原因: {task.reject_reason}"

    def arbitrate_blocked(self, msg: Message) -> str:
        """
        处理阻塞仲裁：分析阻塞原因，决定升级或协调
        """
        task = self.store.get_task(msg.task_id) if msg.task_id else None
        if not task:
            return f"仲裁失败：任务不存在 {msg.task_id}"

        block_reason = msg.payload.get("reason", "")
        blocker = msg.from_agent

        # 判断阻塞类型
        if "依赖" in block_reason or "等待" in block_reason:
            # 依赖阻塞：尝试协调其他 Agent 优先处理
            return self._resolve_dependency_block(task, blocker, block_reason)
        elif "技术不可实现" in block_reason or "架构冲突" in block_reason:
            # 技术阻塞：升级到架构总监或用户
            return self._escalate_technical_block(task, blocker, block_reason)
        elif "权限" in block_reason or "认证" in block_reason:
            # 权限阻塞：升级到安全总监
            return self._escalate_security_block(task, blocker, block_reason)
        else:
            # 通用阻塞：记录并催办
            task.transition(TaskState.BLOCKED, block_reason)
            task.block_reason = block_reason
            self.store.save_task(task)
            return f"阻塞已记录：{blocker.value} - {block_reason}，已进入盯防列表"

    def _resolve_dependency_block(self, task: Task, blocker: AgentRole, reason: str) -> str:
        """协调依赖阻塞"""
        # 简单策略：催办当前阶段的前置任务
        escalate_msg = Message(
            msg_type=MessageType.ESCALATE,
            from_agent=AgentRole.COMMANDER,
            to_agent=AgentRole.COMMANDER,
            task_id=task.task_id,
            phase=task.phase,
            payload={
                "type": "dependency_block",
                "blocker": blocker.value,
                "reason": reason,
                "action": "请检查前置阶段是否已完成交付，必要时协调资源优先处理。",
            },
            priority=2,
        )
        self.bus.send(escalate_msg)
        return f"依赖阻塞协调：{blocker.value} 因依赖问题阻塞，已升级处理"

    def _escalate_technical_block(self, task: Task, blocker: AgentRole, reason: str) -> str:
        """技术阻塞升级"""
        task.transition(TaskState.ESCALATED, f"技术阻塞: {reason}")
        task.block_reason = reason
        self.store.save_task(task)

        # 通知架构总监介入
        arch_msg = Message(
            msg_type=MessageType.ESCALATE,
            from_agent=AgentRole.COMMANDER,
            to_agent=AgentRole.ARCHITECT,
            task_id=task.task_id,
            phase=task.phase,
            payload={
                "type": "technical_block",
                "blocker": blocker.value,
                "reason": reason,
                "action": "请评估技术可行性并提供解决方案或调整建议。",
            },
            priority=3,
        )
        self.bus.send(arch_msg)
        return f"技术阻塞升级：已通知架构总监介入评估"

    def _escalate_security_block(self, task: Task, blocker: AgentRole, reason: str) -> str:
        """权限阻塞升级"""
        sec_msg = Message(
            msg_type=MessageType.ESCALATE,
            from_agent=AgentRole.COMMANDER,
            to_agent=AgentRole.SECURITY,
            task_id=task.task_id,
            phase=task.phase,
            payload={
                "type": "security_block",
                "blocker": blocker.value,
                "reason": reason,
                "action": "请评估安全策略并提供替代方案。",
            },
            priority=3,
        )
        self.bus.send(sec_msg)
        return f"安全阻塞升级：已通知安全总监介入"

    # ---------- 自动修复 ----------

    def check_agent_health(self) -> list[str]:
        """
        检查所有 Agent tmux 会话健康状态
        """
        results = []
        for role in AgentRole:
            if role == AgentRole.COMMANDER:
                continue
            session = f"cmdb-{role.value}"
            try:
                subprocess.run(
                    ["tmux", "has-session", "-t", session],
                    check=True,
                    capture_output=True,
                )
                results.append(f"健康: {role.value}")
            except subprocess.CalledProcessError:
                # 会话不存在，尝试重启
                results.append(self._recover_agent(role))
        return results

    def _recover_agent(self, role: AgentRole) -> str:
        """恢复崩溃的 Agent"""
        session = f"cmdb-{role.value}"
        script = Path("/Users/luopu-b/workspace/cmdb/agent-army/scripts/start-agent-army.sh")

        try:
            # 重启 tmux 会话
            subprocess.run(
                [str(script), role.value],
                check=True,
                capture_output=True,
                timeout=30,
            )

            # 检查该 Agent 是否有未完成任务，重放最近任务
            tasks = self.store.list_tasks()
            pending = [
                t for t in tasks
                if t.assignee == role and t.state in (TaskState.ASSIGNED, TaskState.ACKED, TaskState.IN_PROGRESS)
            ]
            if pending:
                latest = max(pending, key=lambda t: t.updated_at)
                retry_msg = Message(
                    msg_type=MessageType.RETRY,
                    from_agent=AgentRole.COMMANDER,
                    to_agent=role,
                    task_id=latest.task_id,
                    phase=latest.phase,
                    payload={
                        "reason": "Agent 会话崩溃后自动恢复，重放任务",
                        "original_description": latest.description,
                        "recover_time": datetime.now().isoformat(),
                    },
                    priority=2,
                )
                self.bus.send(retry_msg)
                return f"恢复: {role.value} 会话已重启并重放任务 {latest.task_id}"
            else:
                return f"恢复: {role.value} 会话已重启，无待处理任务"
        except Exception as e:
            return f"恢复失败: {role.value} - {e}"

    def retry_failed_delivery(self) -> list[str]:
        """
        检查已交付但长时间未审核的任务，自动催办
        """
        results = []
        tasks = self.store.list_tasks(state=TaskState.IN_REVIEW)
        for task in tasks:
            # 如果超过 2 小时未审核
            updated = datetime.fromisoformat(task.updated_at)
            if (datetime.now() - updated).total_seconds() > 7200:
                alert = Message(
                    msg_type=MessageType.TIMEOUT_ALERT,
                    from_agent=AgentRole.COMMANDER,
                    to_agent=AgentRole.COMMANDER,
                    task_id=task.task_id,
                    phase=task.phase,
                    payload={
                        "type": "review_timeout",
                        "hours_pending": (datetime.now() - updated).total_seconds() / 3600,
                        "message": f"{task.phase} 已交付超过2小时未审核，请尽快处理。",
                    },
                    priority=2,
                )
                self.bus.send(alert)
                results.append(f"催办审核: {task.task_id} {task.phase}")
        return results

    def resolve_deadlock(self) -> list[str]:
        """
        死锁检测与解决：两个任务互相等待的情况
        简化实现：检查 blocked 状态超过 4 小时的任务，强制升级
        """
        results = []
        tasks = self.store.list_tasks(state=TaskState.BLOCKED)
        for task in tasks:
            updated = datetime.fromisoformat(task.updated_at)
            if (datetime.now() - updated).total_seconds() > 14400:  # 4小时
                task.transition(TaskState.ESCALATED, "阻塞超过4小时，强制升级")
                self.store.save_task(task)

                escalate = Message(
                    msg_type=MessageType.ESCALATE,
                    from_agent=AgentRole.COMMANDER,
                    to_agent=AgentRole.COMMANDER,
                    task_id=task.task_id,
                    phase=task.phase,
                    payload={
                        "type": "deadlock",
                        "reason": task.block_reason,
                        "hours_blocked": (datetime.now() - updated).total_seconds() / 3600,
                        "message": "任务阻塞超过4小时，请人工介入处理。",
                    },
                    priority=3,
                )
                self.bus.send(escalate)
                results.append(f"死锁升级: {task.task_id}")
        return results
