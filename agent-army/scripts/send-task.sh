#!/usr/bin/env bash
# 向指定Agent发送任务
# 使用：./send-task.sh <agent名称> "任务内容"

if [[ $# -lt 2 ]]; then
    echo "用法: $0 <agent名称> \"任务内容\""
    echo "示例: $0 开发总监 \"实现用户认证模块\""
    exit 1
fi

AGENT="$1"
TASK="$2"
SESSION="cmdb-${AGENT}"

if ! tmux has-session -t "$SESSION" 2>/dev/null; then
    echo "❌ Agent ${AGENT} 未在运行，请先启动: ./start-agent-army.sh ${AGENT}"
    exit 1
fi

echo "📤 向 ${AGENT} 发送任务: ${TASK}"
tmux send-keys -t "$SESSION" "$TASK" Enter
echo "✅ 任务已发送"
