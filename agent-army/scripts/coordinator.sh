#!/usr/bin/env bash
# 总管协调器 - 已升级为调用 Commander CLI/Daemon
# 保留向后兼容，内部转发给新的 Python 引擎

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMMANDER="$SCRIPT_DIR/../commander"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}

if [[ $# -eq 0 ]]; then
    echo "🎯 CMDB Agent Army - 总管协调器 (已升级)"
    echo ""
    echo "请使用新的统一入口: ./commander"
    echo ""
    echo "常用命令:"
    echo "  ./commander daemon <需求>  启动7×24守护进程"
    echo "  ./commander init <需求>     初始化项目"
    echo "  ./commander tick             执行调度检查"
    echo "  ./commander status           查看项目状态"
    echo "  ./commander board            Kanban 看板"
    echo "  ./commander health           Agent 健康检查"
    echo "  ./commander recover          自动修复"
    echo ""
    exit 0
fi

# 转发给新的 commander 脚本
exec "$COMMANDER" "$@"
