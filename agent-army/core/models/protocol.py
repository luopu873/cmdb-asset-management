"""
Agent 通信协议 - 消息格式、状态机、流转规则
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum, auto
from pathlib import Path
from typing import Any, Optional


class MessageType(Enum):
    """消息类型"""
    TASK_ASSIGN = "task_assign"          # 总管 → 职能Agent：分派任务
    TASK_ACK = "task_ack"                # 职能Agent → 总管：确认接收
    STATUS_REPORT = "status_report"      # 职能Agent → 总管：进度汇报
    DELIVERABLE = "deliverable"          # 职能Agent → 总管：交付物提交
    REVIEW_REQUEST = "review_request"    # 总管 → 审核Agent/用户：请求评审
    REVIEW_APPROVE = "review_approve"    # 审核者 → 总管：通过
    REVIEW_REJECT = "review_reject"      # 审核者 → 总管：打回（带原因）
    BLOCKED = "blocked"                  # 职能Agent → 总管：遇到阻塞
    ESCALATE = "escalate"                # 总管 → 用户：升级处理
    RETRY = "retry"                      # 总管 → 职能Agent：重试
    HEARTBEAT = "heartbeat"              # 任意Agent → 总管：心跳
    TIMEOUT_ALERT = "timeout_alert"      # 总管 → 职能Agent/用户：超时催办
    SYSTEM_RECOVER = "system_recover"    # 总管 → 全体：系统恢复


class TaskState(Enum):
    """任务状态机"""
    PENDING = "pending"                  # 待分派
    ASSIGNED = "assigned"                # 已分派，等待确认
    ACKED = "acked"                      # Agent 已确认
    IN_PROGRESS = "in_progress"          # 执行中
    DELIVERED = "delivered"              # 交付物已提交
    IN_REVIEW = "in_review"              # 审核中
    APPROVED = "approved"                # 审核通过
    REJECTED = "rejected"                # 打回
    BLOCKED = "blocked"                  # 阻塞
    ESCALATED = "escalated"              # 已升级
    DONE = "done"                        # 完成
    FAILED = "failed"                    # 失败（超重试上限）


class AgentRole(Enum):
    """职能Agent角色"""
    COMMANDER = "总管"
    MARKET = "市场总监"
    PRODUCT = "产品总监"
    ARCHITECT = "架构总监"
    SECURITY = "安全总监"
    DATA = "数据总监"
    DEV = "开发总监"
    QA = "测试总监"
    OPS = "运维总监"


# SDLC 阶段定义
SDLC_PHASES = [
    ("调研", AgentRole.MARKET, 2),      # (阶段名, 负责Agent, 超时小时)
    ("PRD", AgentRole.PRODUCT, 4),
    ("架构", AgentRole.ARCHITECT, 6),
    ("安全", AgentRole.SECURITY, 4),
    ("数据", AgentRole.DATA, 4),
    ("开发", AgentRole.DEV, 24),
    ("测试", AgentRole.QA, 8),
    ("部署", AgentRole.OPS, 4),
]

# 审核节点：这些阶段完成后必须暂停等待用户/总管确认
GATE_PHASES = {"PRD", "架构", "测试"}

# 打回权限映射：哪亚Agent可以打回哪些阶段的交付物
REJECT_AUTHORITY = {
    AgentRole.ARCHITECT: {"PRD"},          # 架构总监可打回 PRD
    AgentRole.SECURITY: {"架构", "PRD"},   # 安全总监可打回架构和 PRD
    AgentRole.QA: {"开发"},              # 测试总监可打回开发
}


@dataclass
class Message:
    """通信消息实体"""
    msg_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    msg_type: MessageType = MessageType.TASK_ASSIGN
    from_agent: AgentRole = AgentRole.COMMANDER
    to_agent: AgentRole = AgentRole.MARKET
    task_id: Optional[str] = None
    phase: Optional[str] = None
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    priority: int = 1                       # 1=普通, 2=高, 3=紧急
    retry_count: int = 0
    max_retries: int = 3
    deadline: Optional[str] = None          # ISO 格式截止时间
    parent_msg_id: Optional[str] = None     # 引用上游消息

    def to_dict(self) -> dict:
        d = asdict(self)
        d["msg_type"] = self.msg_type.value
        d["from_agent"] = self.from_agent.value
        d["to_agent"] = self.to_agent.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Message:
        d = dict(d)
        d["msg_type"] = MessageType(d["msg_type"])
        d["from_agent"] = AgentRole(d["from_agent"])
        d["to_agent"] = AgentRole(d["to_agent"])
        return cls(**d)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, text: str) -> Message:
        return cls.from_dict(json.loads(text))


@dataclass
class Task:
    """项目任务实体"""
    task_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    title: str = ""
    description: str = ""
    phase: str = ""
    assignee: AgentRole = AgentRole.MARKET
    state: TaskState = TaskState.PENDING
    deliverable_path: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    deadline: Optional[str] = None
    history: list[dict] = field(default_factory=list)
    block_reason: Optional[str] = None
    reject_reason: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["assignee"] = self.assignee.value
        d["state"] = self.state.value
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Task:
        d = dict(d)
        d["assignee"] = AgentRole(d["assignee"])
        d["state"] = TaskState(d["state"])
        return cls(**d)

    def transition(self, new_state: TaskState, reason: str = "", meta: dict | None = None):
        """状态转移，自动记录历史"""
        old = self.state
        self.state = new_state
        self.updated_at = datetime.now().isoformat()
        self.history.append({
            "timestamp": self.updated_at,
            "from": old.value,
            "to": new_state.value,
            "reason": reason,
            "meta": meta or {}
        })

    def is_overdue(self) -> bool:
        if not self.deadline:
            return False
        return datetime.now() > datetime.fromisoformat(self.deadline)

    def remaining_hours(self) -> float:
        if not self.deadline:
            return float("inf")
        diff = datetime.fromisoformat(self.deadline) - datetime.now()
        return diff.total_seconds() / 3600
