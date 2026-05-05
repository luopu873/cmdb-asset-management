#!/usr/bin/env bash
# 查看 Agent 军团状态 - 已升级为调用 Commander CLI

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ARMY_DIR="$(dirname "$SCRIPT_DIR")"

echo "📊 CMDB Agent Army 状态检查"
echo "============================================"

# 1. tmux 会话状态
echo ""
echo "💼 tmux 会话:"
tmux list-sessions -F '#S' 2>/dev/null | grep '^cmdb-' | while read s; do
    echo "   ✅ $s"
done || echo "   ⚠️ 无活动会话"

# 2. 调用 Commander CLI 查看项目状态
echo ""
echo "📊 项目状态:"
python3 "$ARMY_DIR/core/cli/commander_cli.py" status || true

# 3. 查看 inbox 累积
echo ""
echo "📥 消息队列:"
for d in "$ARMY_DIR/inbox"/*; do
    if [[ -d "$d" ]]; then
        name=$(basename "$d")
        count=$(find "$d" -name '*.json' | wc -l)
        echo "   $name: $count 条未读"
    fi
done

echo ""
echo "============================================"
echo "提示: ./commander board  查看 Kanban 看板"
echo "      ./commander tick   执行调度检查"
echo "      ./commander health Agent 健康检查"
