"""
飞书汇报集成 - 发送卡片消息、进度报告、阻塞告警、关键节点 @用户
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Optional

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.protocol import Task, TaskState, AgentRole


FEISHU_WEBHOOK = os.getenv(
    "FEISHU_WEBHOOK",
    "https://open.feishu.cn/open-apis/bot/v2/hook/fa08a68f-a965-469b-be7a-059ae0d8c786"
)


class FeishuReporter:
    """飞书汇报器"""

    def __init__(self, webhook: Optional[str] = None):
        self.webhook = webhook or FEISHU_WEBHOOK

    def _send(self, payload: dict) -> dict:
        """发送飞书消息"""
        try:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                self.webhook,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode())
        except Exception as e:
            return {"error": str(e), "webhook": self.webhook}

    def send_text(self, text: str, at_all: bool = False) -> dict:
        """发送纯文本"""
        content = {"text": text}
        if at_all:
            content["text"] += "\n<at user_id=\"all\"></at>"
        return self._send({"msg_type": "text", "content": content})

    def send_rich_text(self, title: str, content: list[list[dict]], at_all: bool = False) -> dict:
        """发送富文本消息
        content 格式：[[{"tag": "text", "text": "xxx"}, {"tag": "a", "text": "链接", "href": "url"}]]
        """
        post = {
            "zh_cn": {
                "title": title,
                "content": content,
            }
        }
        return self._send({"msg_type": "post", "content": {"post": post}})

    def send_card(self, header: str, elements: list[dict]) -> dict:
        """发送交互卡片"""
        return self._send({
            "msg_type": "interactive",
            "card": {
                "header": {
                    "title": {"tag": "plain_text", "content": header},
                    "template": "blue",
                },
                "elements": elements,
            }
        })

    # ---------- 业务封装 ----------

    def report_project_start(self, project_id: str, requirement: str):
        """项目启动汇报"""
        return self.send_rich_text(
            title=f"🚀 CMDB项目启动 - {project_id}",
            content=[
                [{"tag": "text", "text": f"需求: {requirement}"}],
                [{"tag": "text", "text": "已启动SDLC流程，第一阶段（调研）已分派。"}],
            ],
        )

    def report_gate_review(self, task: Task, deliverable_path: Optional[str] = None):
        """关键节点审核请求（必须 @用户）"""
        elements = [
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**{task.phase}** 阶段已完成，请评审。"},
            },
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"执行人: {task.assignee.value}\n交付物: {deliverable_path or 'N/A'}"},
            },
            {
                "tag": "action",
                "actions": [
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": "✅ 确认通过"},
                        "type": "primary",
                        "value": {"action": "approve", "task_id": task.task_id},
                    },
                    {
                        "tag": "button",
                        "text": {"tag": "plain_text", "content": "❌ 打回修改"},
                        "type": "danger",
                        "value": {"action": "reject", "task_id": task.task_id},
                    },
                ],
            },
        ]
        return self.send_card(
            header=f"📋 审核请求 - {task.phase}",
            elements=elements,
        )

    def report_progress(self, dashboard: dict):
        """定期进度汇报"""
        states = dashboard.get("state_distribution", {})
        state_lines = "\n".join([f"- {k}: {v}" for k, v in states.items()])

        color = "green"
        if dashboard.get("blocked_tasks", 0) > 0:
            color = "red"
        elif dashboard.get("overdue_tasks", 0) > 0:
            color = "orange"

        elements = [
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"**{dashboard.get('project_id', 'N/A')}**\n当前阶段: {dashboard.get('current_phase', 'N/A')}"},
            },
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"总任务: {dashboard.get('total_tasks', 0)}\n活跃: {dashboard.get('active_tasks', 0)}\n超时: {dashboard.get('overdue_tasks', 0)}\n阻塞: {dashboard.get('blocked_tasks', 0)}"},
            },
            {
                "tag": "div",
                "text": {"tag": "lark_md", "content": f"状态分布:\n{state_lines}"},
            },
        ]
        return self.send_card(
            header="📊 项目进度看板",
            elements=elements,
        )

    def report_block_alert(self, task: Task):
        """阻塞告警"""
        return self.send_rich_text(
            title=f"⚠️ 阻塞告警 - {task.phase}",
            content=[
                [{"tag": "text", "text": f"任务: {task.title}"}],
                [{"tag": "text", "text": f"负责人: {task.assignee.value}"}],
                [{"tag": "text", "text": f"阻塞原因: {task.block_reason}"}],
                [{"tag": "text", "text": "请尽快处理或升级。"}],
            ],
            at_all=True,
        )

    def report_escalation(self, task: Task, reason: str):
        """升级通知"""
        return self.send_rich_text(
            title=f"🚨 升级通知 - {task.phase}",
            content=[
                [{"tag": "text", "text": f"任务 {task.task_id} 需要人工介入。"}],
                [{"tag": "text", "text": f"升级原因: {reason}"}],
                [{"tag": "text", "text": f"当前处理人: {task.assignee.value}"}],
            ],
            at_all=True,
        )

    def report_project_complete(self, project_id: str, stats: dict):
        """项目完成汇报"""
        return self.send_rich_text(
            title=f"🎉 项目交付完成 - {project_id}",
            content=[
                [{"tag": "text", "text": f"总耗时: {stats.get('total_hours', 'N/A')} 小时"}],
                [{"tag": "text", "text": f"代码行数: {stats.get('lines_of_code', 'N/A')}"}],
                [{"tag": "text", "text": f"测试用例: {stats.get('test_cases', 'N/A')} (通过率 {stats.get('pass_rate', 'N/A')})"}],
                [{"tag": "text", "text": f"文档产出: {stats.get('documents', 'N/A')} 份"}],
                [{"tag": "text", "text": "感谢各位总监的协作！"}],
            ],
        )

    def report_daily_digest(self, dashboard: dict):
        """每日摘要"""
        return self.send_rich_text(
            title="📋 CMDB项目每日摘要",
            content=[
                [{"tag": "text", "text": f"日期: {datetime.now().strftime('%Y-%m-%d')}"}],
                [{"tag": "text", "text": f"当前阶段: {dashboard.get('current_phase', 'N/A')}"}],
                [{"tag": "text", "text": f"任务总数: {dashboard.get('total_tasks', 0)} | 活跃: {dashboard.get('active_tasks', 0)} | 超时: {dashboard.get('overdue_tasks', 0)} | 阻塞: {dashboard.get('blocked_tasks', 0)}"}],
            ],
        )
