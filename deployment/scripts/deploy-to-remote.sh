#!/usr/bin/env bash
# =============================================================================
# CMDB 远程部署脚本
# 运维总监出品 | 通过 rsync + ssh 将代码同步到远程服务器并执行部署
# 用法: ./deploy-to-remote.sh [dev|test|prod] [--build]
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ROOT_DIR="$(dirname "$PROJECT_DIR")"

ENV="${1:-test}"
BUILD_FLAG=""
shift || true
while [[ $# -gt 0 ]]; do
    case "$1" in
        --build) BUILD_FLAG="--build" ;;
        *) echo "未知参数: $1"; exit 1 ;;
    esac
    shift
done

# -----------------------------------------------------------------------------
# 远程服务器配置
# -----------------------------------------------------------------------------
REMOTE_HOST="${REMOTE_HOST:-192.168.1.200}"
REMOTE_USER="${REMOTE_USER:-luopu}"
REMOTE_PASS="${REMOTE_PASS:-luopu890!@#}"
REMOTE_DIR="${REMOTE_DIR:-/opt/cmdb}"
ENV_FILE="${ROOT_DIR}/.env.${ENV}"

# 检查 sshpass
command -v sshpass >/dev/null 2>&1 || { echo "[ERROR] sshpass 未安装，请先执行: brew install sshpass"; exit 1; }

# 检查环境变量文件
if [[ ! -f "$ENV_FILE" ]]; then
    echo "[WARN] 环境文件不存在: $ENV_FILE，使用 .env.example 作为模板"
    ENV_FILE="${ROOT_DIR}/.env.example"
fi

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info()  { echo -e "${BLUE}[INFO]${NC}  $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_ok()    { echo -e "${GREEN}[OK]${NC}   $1"; }

# -----------------------------------------------------------------------------
# 步骤1: 同步代码到远程服务器
# -----------------------------------------------------------------------------
sync_code() {
    log_info "正在同步代码到 ${REMOTE_HOST}:${REMOTE_DIR} ..."

    # 创建远程目录
    sshpass -p "$REMOTE_PASS" ssh -o StrictHostKeyChecking=no "${REMOTE_USER}@${REMOTE_HOST}" \
        "mkdir -p ${REMOTE_DIR}" 2>/dev/null

    # rsync 同步（排除不必要文件）
    sshpass -p "$REMOTE_PASS" rsync -avz --delete \
        --exclude='.git' \
        --exclude='.DS_Store' \
        --exclude='node_modules' \
        --exclude='__pycache__' \
        --exclude='.venv' \
        --exclude='.pytest_cache' \
        --exclude='*.pyc' \
        --exclude='dist' \
        --exclude='reports/*.html' \
        -e "ssh -o StrictHostKeyChecking=no" \
        "${ROOT_DIR}/" \
        "${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_DIR}/"

    log_ok "代码同步完成"
}

# -----------------------------------------------------------------------------
# 步骤2: 复制环境配置文件
# -----------------------------------------------------------------------------
sync_env() {
    log_info "同步环境配置文件..."

    sshpass -p "$REMOTE_PASS" scp -o StrictHostKeyChecking=no \
        "$ENV_FILE" \
        "${REMOTE_USER}@${REMOTE_HOST}:${REMOTE_DIR}/deployment/.env"

    log_ok "环境配置同步完成"
}

# -----------------------------------------------------------------------------
# 步骤3: 远程执行部署
# -----------------------------------------------------------------------------
remote_deploy() {
    log_info "在远程服务器执行部署..."

    sshpass -p "$REMOTE_PASS" ssh -o StrictHostKeyChecking=no "${REMOTE_USER}@${REMOTE_HOST}" \
        "cd ${REMOTE_DIR}/deployment && bash scripts/deploy.sh ${ENV} ${BUILD_FLAG}" 2>&1

    log_ok "远程部署命令已发送"
}

# -----------------------------------------------------------------------------
# 步骤4: 健康检查
# -----------------------------------------------------------------------------
health_check_remote() {
    log_info "等待服务启动并执行健康检查..."
    sleep 10

    local api_health
    api_health=$(sshpass -p "$REMOTE_PASS" ssh -o StrictHostKeyChecking=no "${REMOTE_USER}@${REMOTE_HOST}" \
        "curl -fsS http://localhost:8000/health 2>/dev/null || echo 'FAIL'")

    if [[ "$api_health" == *"ok"* ]]; then
        log_ok "远程 API 健康检查通过: $api_health"
    else
        log_warn "远程 API 健康检查未通过，请手动检查日志"
    fi
}

# =============================================================================
# 主流程
# =============================================================================
main() {
    echo "============================================================================="
    echo "                    CMDB 远程部署脚本 v1.0"
    echo "============================================================================="
    echo "  目标环境: ${ENV}"
    echo "  目标服务器: ${REMOTE_HOST}"
    echo "  部署路径: ${REMOTE_DIR}"
    echo "============================================================================="

    sync_code
    sync_env
    remote_deploy
    health_check_remote

    log_ok "部署流程执行完毕"
}

main "$@"
