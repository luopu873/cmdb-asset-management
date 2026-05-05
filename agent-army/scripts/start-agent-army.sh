#!/usr/bin/env bash
# CMDB多Agent军团启动脚本
# 使用：./start-agent-army.sh [指定Agent名称]，不指定则启动全部

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARMY_DIR="$(dirname "$SCRIPT_DIR")"
PROFILE_DIR="$ARMY_DIR/profiles"
LOG_DIR="$ARMY_DIR/logs"
WORK_DIR="/Users/luopu-b/workspace/cmdb"

# 确保目录存在
mkdir -p "$LOG_DIR"

# Agent列表
AGENTS=(总管 市场总监 产品总监 架构总监 安全总监 数据总监 开发总监 测试总监 运维总监)

# 检查依赖
if ! command -v tmux &>/dev/null; then
    echo "❌ 错误：tmux 未安装，请先运行: brew install tmux"
    exit 1
fi

if ! command -v hermes &>/dev/null; then
    echo "❌ 错误：hermes 未安装"
    exit 1
fi

# 检查本地Claude Code（开发总监专用）
if ! command -v claude &>/dev/null; then
    echo "⚠️ 警告：本地 Claude Code 未找到，开发总监将无法自动编码"
fi

start_agent() {
    local name="$1"
    local profile_file="$PROFILE_DIR/${name}.json"
    local session_name="cmdb-${name}"

    if [[ ! -f "$profile_file" ]]; then
        echo "❌ 找不到配置文件: $profile_file"
        return 1
    fi

    # 如果会话已存在，先关闭
    if tmux has-session -t "$session_name" 2>/dev/null; then
        echo "🔄 重启 Agent: ${name}"
        tmux kill-session -t "$session_name"
    else
        echo "🚀 启动 Agent: ${name}"
    fi

    # 读取JSON配置
    local system_prompt
    system_prompt=$(python3 -c "import json; print(json.load(open('$profile_file'))['system_prompt'])" 2>/dev/null || echo "")

    # 创建tmux会话
    # 使用 hermes 启动，并设置工作目录
    tmux new-session -d -s "$session_name" -c "$WORK_DIR"

    # 在会话中启动 hermes，带上特定的系统提示
    if [[ -n "$system_prompt" ]]; then
        # 将系统提示写入临时文件，然后让 hermes 加载
        local prompt_file="$LOG_DIR/${name}_system_prompt.txt"
        printf '%s\n' "$system_prompt" > "$prompt_file"
        
        # 通过 send-keys 启动 hermes
        tmux send-keys -t "$session_name" "cd '$WORK_DIR' && hermes chat -q '请你开始工作，你的角色是：${name}。工作目录: ${WORK_DIR}'" Enter
    else
        tmux send-keys -t "$session_name" "cd '$WORK_DIR' && hermes chat -q '你是CMDB项目的${name}，已就位。请等待总管分配任务。'" Enter
    fi

    echo "   ✅ ${name} 已启动 (tmux session: ${session_name})"
    echo "   📁 工作目录: ${WORK_DIR}"
}

# 如果指定了参数，只启动指定Agent
if [[ $# -gt 0 ]]; then
    target="$1"
    found=false
    for agent in "${AGENTS[@]}"; do
        if [[ "$agent" == "$target" ]]; then
            found=true
            break
        fi
    done
    if [[ "$found" == false ]]; then
        echo "❌ 未知Agent: $target"
        echo "可用Agent: ${AGENTS[*]}"
        exit 1
    fi
    start_agent "$target"
else
    # 启动全部Agent
    echo "🚀 CMDB多Agent军团全量启动..."
    echo "============================================"
    for agent in "${AGENTS[@]}"; do
        start_agent "$agent"
        sleep 2
    done
    echo "============================================"
    echo "🎉 所有Agent已启动完成！"
    echo ""
    echo "📋 查看状态: ./scripts/status.sh"
    echo "💡 进入总管: tmux attach -t cmdb-总管"
    echo "💡 进入开发总监: tmux attach -t cmdb-开发总监"
    echo "💡 其他Agent: tmux attach -t cmdb-<agent名>"
    echo "🚫 停止全部: ./scripts/stop-agent-army.sh"
fi
