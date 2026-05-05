"""
Commander CLI - 总管控制台
支持创建项目、派发任务、审核确认、查看看板、检查健康
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent.parent))

from models.protocol import Message, MessageType, TaskState, AgentRole
from engine.scheduler import Scheduler
from engine.arbiter import Arbiter
from engine.bus import MessageBus
from engine.state_store import StateStore
from connectors.reporter import FeishuReporter


class CommanderCLI:
    def __init__(self):
        self.scheduler = Scheduler()
        self.arbiter = Arbiter()
        self.bus = MessageBus()
        self.store = StateStore()
        self.reporter = FeishuReporter()

    # ---------- 项目管理 ----------
    def cmd_init(self, requirement: str):
        """初始化项目"""
        pid = self.scheduler.create_project(requirement)
        print(f"🎯 项目已创建: {pid}")
        print(f"   需求: {requirement}")
        print(f"   第一阶段: 调研 → 市场总监")
        self.reporter.report_project_start(pid, requirement)
        return pid

    def cmd_tick(self):
        """执行一次调度 tick"""
        actions = self.scheduler.tick()
        if not actions:
            print("✅ 当前无需处理事项")
        for a in actions:
            print(f"  • {a}")
        return actions

    def cmd_status(self):
        """查看项目状态"""
        proj = self.store.get_active_project()
        if not proj:
            print("⚠️ 没有活跃项目")
            return

        dash = self.scheduler.get_dashboard()
        print(f"\n📊 项目看板: {proj['project_id']}")
        print(f"   当前阶段: {proj['current_phase']}")
        print(f"   状态: {proj['overall_state']}")
        print(f"\n   任务统计:")
        print(f"   总任务: {dash['total_tasks']}")
        print(f"   活跃:   {dash['active_tasks']}")
        print(f"   超时:   {dash['overdue_tasks']}")
        print(f"   阻塞:   {dash['blocked_tasks']}")
        print(f"\n   状态分布: {json.dumps(dash['state_distribution'], ensure_ascii=False)}")

        # 详细任务列表
        tasks = self.store.list_tasks()
        if tasks:
            print(f"\n   任务列表:")
            for t in tasks:
                overdue_flag = " ⏰" if t.is_overdue() else ""
                print(f"   [{t.state.value:12}] {t.task_id} | {t.phase:8} | {t.assignee.value:8} | {t.title}{overdue_flag}")

    def cmd_approve(self, task_id: str, reason: str = ""):
        """审核通过"""
        result = self.scheduler.on_user_review(task_id, True, reason)
        print(f"✅ {result}")
        return result

    def cmd_reject(self, task_id: str, reason: str):
        """审核打回"""
        if not reason:
            print("❌ 打回必须提供原因")
            return
        result = self.scheduler.on_user_review(task_id, False, reason)
        print(f"❌ {result}")
        return result

    def cmd_health(self):
        """检查 Agent 健康"""
        results = self.arbiter.check_agent_health()
        print("\n🏥 Agent 健康检查:")
        for r in results:
            icon = "✅" if "健康" in r or "恢复" in r else "❌"
            print(f"   {icon} {r}")

    def cmd_recover(self):
        """执行自动修复"""
        print("\n🔧 自动修复中...")
        results = []
        results.extend(self.arbiter.retry_failed_delivery())
        results.extend(self.arbiter.resolve_deadlock())
        results.extend(self.arbiter.check_agent_health())
        if not results:
            print("   ✅ 无需修复事项")
        for r in results:
            print(f"   • {r}")

    def cmd_inbox(self, agent: str = "总管"):
        """查看 inbox"""
        role = AgentRole(agent)
        msgs = self.bus.peek(role)
        print(f"\n📥 {agent} 的 inbox ({len(msgs)} 条):")
        for m in msgs:
            print(f"   [{m.msg_type.value:16}] 来自: {m.from_agent.value:8} | 任务: {m.task_id or 'N/A':8} | {m.payload.get('title', '')}")

    def cmd_send(self, to_agent: str, msg_type: str, payload: str, task_id: str = ""):
        """手动发送消息"""
        msg = Message(
            msg_type=MessageType(msg_type),
            from_agent=AgentRole.COMMANDER,
            to_agent=AgentRole(to_agent),
            task_id=task_id or None,
            payload=json.loads(payload) if payload else {},
        )
        self.bus.send(msg)
        print(f"📤 已发送 {msg_type} 到 {to_agent}")

    def cmd_report(self):
        """手动发送进度汇报"""
        dash = self.scheduler.get_dashboard()
        self.reporter.report_progress(dash)
        print("📊 进度汇报已发送")

    def cmd_board(self):
        """打印 kanban 风格看板"""
        tasks = self.store.list_tasks()
        columns = {
            "pending": [], "assigned": [], "acked": [], "in_progress": [],
            "delivered": [], "in_review": [], "approved": [],
            "rejected": [], "blocked": [], "escalated": [], "done": [], "failed": [],
        }
        for t in tasks:
            columns.setdefault(t.state.value, []).append(t)

        print("\n" + "="*80)
        print("📊 CMDB 项目 Kanban")
        print("="*80)
        for state, items in columns.items():
            if not items:
                continue
            emoji = {
                "pending": "⏳", "assigned": "📌", "acked": "👍",
                "in_progress": "🚧", "delivered": "📦", "in_review": "👀",
                "approved": "✅", "rejected": "❌", "blocked": "🚫",
                "escalated": "🚨", "done": "🎉", "failed": "☠️",
            }.get(state, "○")
            print(f"\n{emoji} {state.upper()} ({len(items)})")
            print("-" * 40)
            for t in items:
                print(f"   {t.task_id} | {t.phase:8} | {t.assignee.value:8} | {t.title[:30]}")
        print("="*80)


def main():
    parser = argparse.ArgumentParser(description="Commander CLI - CMDB 多Agent调度")
    sub = parser.add_subparsers(dest="command")

    # init
    p_init = sub.add_parser("init", help="创建项目")
    p_init.add_argument("requirement", help="需求描述")

    # tick
    sub.add_parser("tick", help="执行调度检查")

    # status
    sub.add_parser("status", help="项目状态")

    # approve
    p_appr = sub.add_parser("approve", help="审核通过")
    p_appr.add_argument("task_id")
    p_appr.add_argument("--reason", default="", help="通过原因")

    # reject
    p_rej = sub.add_parser("reject", help="审核打回")
    p_rej.add_argument("task_id")
    p_rej.add_argument("--reason", required=True, help="打回原因")

    # health
    sub.add_parser("health", help="Agent 健康检查")

    # recover
    sub.add_parser("recover", help="自动修复")

    # inbox
    p_inbox = sub.add_parser("inbox", help="查看 inbox")
    p_inbox.add_argument("--agent", default="总管")

    # send
    p_send = sub.add_parser("send", help="手动发消息")
    p_send.add_argument("to_agent")
    p_send.add_argument("msg_type")
    p_send.add_argument("--payload", default="{}")
    p_send.add_argument("--task-id", default="")

    # report
    sub.add_parser("report", help="发送进度汇报")

    # board
    sub.add_parser("board", help="Kanban 看板")

    args = parser.parse_args()
    cli = CommanderCLI()

    if args.command == "init":
        cli.cmd_init(args.requirement)
    elif args.command == "tick":
        cli.cmd_tick()
    elif args.command == "status":
        cli.cmd_status()
    elif args.command == "approve":
        cli.cmd_approve(args.task_id, args.reason)
    elif args.command == "reject":
        cli.cmd_reject(args.task_id, args.reason)
    elif args.command == "health":
        cli.cmd_health()
    elif args.command == "recover":
        cli.cmd_recover()
    elif args.command == "inbox":
        cli.cmd_inbox(args.agent)
    elif args.command == "send":
        cli.cmd_send(args.to_agent, args.msg_type, args.payload, args.task_id)
    elif args.command == "report":
        cli.cmd_report()
    elif args.command == "board":
        cli.cmd_board()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
