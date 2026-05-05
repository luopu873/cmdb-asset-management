"""
消息总线 - 基于文件系统的 Inbox/Outbox 实现
支持多 Agent 并发读写，无需 Redis 等外部依赖
"""
from __future__ import annotations

import fcntl
import json
import os
import time
from pathlib import Path
from typing import Callable, Optional

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.protocol import Message, MessageType, AgentRole


class MessageBus:
    """文件系统消息总线"""

    def __init__(self, base_dir: str = "/Users/luopu-b/workspace/cmdb/agent-army"):
        self.base = Path(base_dir)
        self.inbox = self.base / "inbox"
        self.outbox = self.base / "outbox"
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.outbox.mkdir(parents=True, exist_ok=True)

        # 为每个 Agent 创建子目录
        for role in AgentRole:
            (self.inbox / role.value).mkdir(exist_ok=True)
            (self.outbox / role.value).mkdir(exist_ok=True)

    def send(self, msg: Message) -> str:
        """发送消息：写入目标 Agent 的 inbox"""
        target_dir = self.inbox / msg.to_agent.value
        filepath = target_dir / f"{msg.created_at.replace(':', '-')}_{msg.msg_id}.json"
        filepath.write_text(msg.to_json(), encoding="utf-8")
        return str(filepath)

    def broadcast(self, msg: Message, roles: Optional[list[AgentRole]] = None):
        """广播消息：发给多个 Agent"""
        targets = roles or [r for r in AgentRole if r != msg.from_agent]
        paths = []
        for role in targets:
            m = Message(
                msg_type=msg.msg_type,
                from_agent=msg.from_agent,
                to_agent=role,
                task_id=msg.task_id,
                phase=msg.phase,
                payload=msg.payload,
                priority=msg.priority,
                parent_msg_id=msg.msg_id,
            )
            paths.append(self.send(m))
        return paths

    def poll(self, agent: AgentRole, unread_only: bool = True) -> list[Message]:
        """轮询某 Agent 的 inbox，返回消息列表"""
        inbox_dir = self.inbox / agent.value
        messages = []
        for f in sorted(inbox_dir.glob("*.json")):
            try:
                msg = Message.from_json(f.read_text(encoding="utf-8"))
                messages.append(msg)
                if unread_only:
                    # 已读移移到 outbox/对应agent/
                    read_dir = self.outbox / agent.value / "read"
                    read_dir.mkdir(exist_ok=True)
                    f.rename(read_dir / f.name)
            except Exception:
                continue
        return messages

    def peek(self, agent: AgentRole) -> list[Message]:
        """只查看不移动"""
        inbox_dir = self.inbox / agent.value
        messages = []
        for f in sorted(inbox_dir.glob("*.json")):
            try:
                messages.append(Message.from_json(f.read_text(encoding="utf-8")))
            except Exception:
                continue
        return messages

    def get_latest(self, agent: AgentRole, msg_type: Optional[MessageType] = None) -> Optional[Message]:
        """获取最新的一条消息"""
        msgs = self.peek(agent)
        if msg_type:
            msgs = [m for m in msgs if m.msg_type == msg_type]
        return msgs[-1] if msgs else None

    def clear_inbox(self, agent: AgentRole):
        """清空 inbox"""
        for f in (self.inbox / agent.value).glob("*.json"):
            f.unlink()

    def archive(self, agent: AgentRole, days: int = 7):
        """归档旧消息"""
        # 简单实现：移动到 archive 目录
        archive_dir = self.base / "archive" / agent.value
        archive_dir.mkdir(parents=True, exist_ok=True)
        cutoff = time.time() - days * 86400
        for f in (self.inbox / agent.value).glob("*.json"):
            if f.stat().st_mtime < cutoff:
                f.rename(archive_dir / f.name)
