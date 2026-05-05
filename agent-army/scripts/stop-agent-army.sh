#!/usr/bin/env bash
# CMDB多Agent军团停止脚本

AGENTS=(总管 市场总监 产品总监 架构总监 安全总监 数据总监 开发总监 测试总监 运维总监)

if [[ $# -gt 0 ]]; then
    target="$1"
    session_name="cmdb-${target}"
    if tmux has-session -t "$session_name" 2>/dev/null; then
        echo "💀 停止 Agent: ${target}"
        tmux send-keys -t "$session_name" C-c
        sleep 1
        tmux kill-session -t "$session_name"
        echo "   ✅ ${target} 已停止"
    else
        echo "⚠️ Agent ${target} 未在运行"
    fi
else
    echo "🚫 正在停止所有Agent..."
    for agent in "${AGENTS[@]}"; do
        session_name="cmdb-${agent}"
        if tmux has-session -t "$session_name" 2>/dev/null; then
            echo "   💀 停止 ${agent}..."
            tmux send-keys -t "$session_name" C-c 2>/dev/null || true
            sleep 1
            tmux kill-session -t "$session_name" 2>/dev/null || true
        fi
    done
    echo "✅ 所有Agent已停止"
fi
