#!/usr/bin/env bash
# 开发总监 - Claude Code 桥接脚本
# 用于在独立tmux会话中启动Claude Code，并接收开发任务

set -euo pipefail

SESSION="cmdb-dev-claude"
WORK_DIR="/Users/luopu-b/workspace/cmdb"

start_claude_session() {
    if tmux has-session -t "$SESSION" 2>/dev/null; then
        echo "🔄 Claude桥接会话已存在，重启中..."
        tmux kill-session -t "$SESSION"
    fi

    echo "🚀 启动 Claude Code 开发会话..."
    tmux new-session -d -s "$SESSION" -c "$WORK_DIR"
    
    # 等待会话启动
    sleep 2
    
    # 启动Claude Code
    tmux send-keys -t "$SESSION" "claude --acp --stdio" Enter
    
    sleep 5
    echo "✅ Claude Code 已就绪 (tmux: ${SESSION})"
    echo "   进入: tmux attach -t ${SESSION}"
}

send_dev_task() {
    local task="$1"
    if ! tmux has-session -t "$SESSION" 2>/dev/null; then
        start_claude_session
    fi
    
    echo "📤 发送开发任务给Claude: ${task}"
    tmux send-keys -t "$SESSION" "$task" Enter
}

case "${1:-}" in
    start)
        start_claude_session
        ;;
    task)
        if [[ $# -lt 2 ]]; then
            echo "用法: $0 task '任务描述'"
            exit 1
        fi
        shift
        send_dev_task "$*"
        ;;
    status)
        if tmux has-session -t "$SESSION" 2>/dev/null; then
            echo "🟢 Claude会话运行中 (tmux attach -t ${SESSION})"
        else
            echo "⚪ Claude会话已停止"
        fi
        ;;
    stop)
        if tmux has-session -t "$SESSION" 2>/dev/null; then
            tmux kill-session -t "$SESSION"
            echo "✅ 已停止"
        fi
        ;;
    *)
        echo "用法: $0 {start|task|status|stop}"
        echo "  start          启动Claude Code会话"
        echo "  task '描述'   发送开发任务"
        echo "  status         查看状态"
        echo "  stop           停止会话"
        ;;
esac
