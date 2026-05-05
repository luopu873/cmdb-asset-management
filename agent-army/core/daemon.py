"""
Commander Daemon - 总管守护进程
7×24 小时运行：tick 调度、健康检查、自动修复、飞书汇报
"""
from __future__ import annotations

import argparse
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from engine.scheduler import Scheduler
from engine.arbiter import Arbiter
from engine.bus import MessageBus
from engine.state_store import StateStore
from connectors.reporter import FeishuReporter
from models.protocol import AgentRole


class CommanderDaemon:
    """总管守护进程"""

    def __init__(self, tick_interval: int = 60, health_interval: int = 300, report_interval: int = 3600):
        self.tick_interval = tick_interval      # 调度 tick 间隔（秒）
        self.health_interval = health_interval  # 健康检查间隔（秒）
        self.report_interval = report_interval  # 进度汇报间隔（秒）

        self.scheduler = Scheduler()
        self.arbiter = Arbiter()
        self.bus = MessageBus()
        self.store = StateStore()
        self.reporter = FeishuReporter()

        self.running = False
        self.last_health = 0
        self.last_report = 0

        signal.signal(signal.SIGTERM, self._on_signal)
        signal.signal(signal.SIGINT, self._on_signal)

    def _on_signal(self, signum, frame):
        print(f"\n🛑 收到信号 {signum}，正在停止...")
        self.running = False

    def run(self):
        """主循环"""
        print("🚀 Commander Daemon 已启动")
        print(f"   tick 间隔: {self.tick_interval}s")
        print(f"   健康检查: {self.health_interval}s")
        print(f"   汇报间隔: {self.report_interval}s")
        print("按 Ctrl+C 停止\n")

        self.running = True
        while self.running:
            now = time.time()

            try:
                # 0. 处理 inbox 消息
                for role in AgentRole:
                    if role == AgentRole.COMMANDER:
                        continue
                    msgs = self.bus.poll(role)
                    for msg in msgs:
                        # 只处理发给总管的消息
                        if msg.to_agent == AgentRole.COMMANDER:
                            result = self.scheduler.on_agent_report(msg)
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 消息处理: {result}")
                            self.store.archive_message(msg)

                # 1. 调度 tick
                actions = self.scheduler.tick()
                if actions:
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] 调度动作:")
                    for a in actions:
                        print(f"   • {a}")

                # 2. 健康检查与自动修复
                if now - self.last_health >= self.health_interval:
                    self.last_health = now
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] 健康检查中...")
                    results = self.arbiter.check_agent_health()
                    results.extend(self.arbiter.retry_failed_delivery())
                    results.extend(self.arbiter.resolve_deadlock())
                    for r in results:
                        print(f"   • {r}")

                # 3. 定期汇报
                if now - self.last_report >= self.report_interval:
                    self.last_report = now
                    dash = self.scheduler.get_dashboard()
                    self.reporter.report_progress(dash)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] 已发送定期进度汇报")

            except Exception as e:
                import traceback
                print(f"❌ 循环异常: {e}")
                traceback.print_exc()

            # 等待
            for _ in range(self.tick_interval):
                if not self.running:
                    break
                time.sleep(1)

        print("👋 Commander Daemon 已停止")


def main():
    parser = argparse.ArgumentParser(description="Commander Daemon")
    parser.add_argument("--tick", type=int, default=60, help="Tick 间隔(秒)")
    parser.add_argument("--health", type=int, default=300, help="健康检查间隔(秒)")
    parser.add_argument("--report", type=int, default=3600, help="汇报间隔(秒)")
    parser.add_argument("--daemon", action="store_true", help="后台运行")
    args = parser.parse_args()

    daemon = CommanderDaemon(
        tick_interval=args.tick,
        health_interval=args.health,
        report_interval=args.report,
    )

    if args.daemon:
        # 后台运行：双进程 detach
        pid = os.fork()
        if pid > 0:
            print(f"🐼 守护进程已启动 (PID: {pid})")
            sys.exit(0)
        os.setsid()
        os.umask(0)
        # 重定向输出
        log_file = open("/Users/luopu-b/workspace/cmdb/agent-army/logs/daemon.log", "a")
        sys.stdout = log_file
        sys.stderr = log_file
        daemon.run()
    else:
        daemon.run()


if __name__ == "__main__":
    main()
