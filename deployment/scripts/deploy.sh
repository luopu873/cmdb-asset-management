#!/usr/bin/env bash
# =============================================================================
# CMDB 一键部署脚本
# 支持: dev / test / prod 环境
# 用法: ./deploy.sh [dev|test|prod] [--build] [--clean]
# =============================================================================

set -euo pipefail

# -----------------------------------------------------------------------------
# Docker Compose 命令兼容性（支持 v1 和 v2）
# -----------------------------------------------------------------------------
if command -v docker-compose >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker-compose"
elif docker compose version >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker compose"
else
    echo "[ERROR] Docker Compose 未安装"
    exit 1
fi

# -----------------------------------------------------------------------------
# 配置
# -----------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ENV="${1:-dev}"
BUILD_FLAG=false
CLEAN_FLAG=false
STACK_NAME="cmdb"

# 解析参数
shift || true
while [[ $# -gt 0 ]]; do
    case "$1" in
        --build) BUILD_FLAG=true ;;
        --clean) CLEAN_FLAG=true ;;
        *) echo "未知参数: $1"; exit 1 ;;
    esac
    shift
done

# 色彩输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info()  { echo -e "${BLUE}[INFO]${NC}  $1"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $1"; }
log_error() { echo -e "${RED}[ERROR]${NC} $1"; }
log_ok()    { echo -e "${GREEN}[OK]${NC}   $1"; }

# -----------------------------------------------------------------------------
# 前置检查
# -----------------------------------------------------------------------------
check_prerequisites() {
    log_info "检查环境依赖..."

    command -v docker >/dev/null 2>&1 || { log_error "Docker 未安装"; exit 1; }

    # 检查 Docker 守护进程
    if ! docker info >/dev/null 2>&1; then
        log_error "Docker 守护进程未运行"
        exit 1
    fi

    # 检查 .env 文件
    if [[ ! -f "$PROJECT_DIR/.env" ]]; then
        log_warn ".env 文件不存在，复制模板..."
        cp "$PROJECT_DIR/.env.example" "$PROJECT_DIR/.env"
        log_warn "请修改 $PROJECT_DIR/.env 后重新执行"
        exit 1
    fi

    # 检查 Nginx 配置
    if [[ ! -f "$PROJECT_DIR/envs/$ENV/nginx.conf" ]]; then
        log_warn "Nginx 配置不存在: envs/$ENV/nginx.conf，复制 dev 配置..."
        cp "$PROJECT_DIR/envs/dev/nginx.conf" "$PROJECT_DIR/envs/$ENV/nginx.conf"
    fi

    log_ok "环境检查通过"
}

# -----------------------------------------------------------------------------
# 清理（危险操作）
# -----------------------------------------------------------------------------
clean_environment() {
    log_warn "即将清理 $ENV 环境的所有数据和容器..."
    read -p "确定继续吗? [y/N] " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_info "已取消清理"
        return 0
    fi

    cd "$PROJECT_DIR"

    # 停止并删除容器
    DOCKER_COMPOSE -p "$STACK_NAME-$ENV" down -v --remove-orphans 2>/dev/null || true

    # 删除未使用的卷
    docker volume prune -f

    # 删除未使用的镜像（可选）
    # docker image prune -af

    log_ok "$ENV 环境已清理"
}

# -----------------------------------------------------------------------------
# 构建镜像
# -----------------------------------------------------------------------------
build_images() {
    if [[ "$BUILD_FLAG" != true ]]; then
        log_info "跳过构建阶段（使用 --build 强制构建）"
        return 0
    fi

    log_info "开始构建 Docker 镜像..."
    cd "$PROJECT_DIR"

    # 设置构建参数
    export DOCKER_BUILDKIT=1
    export COMPOSE_DOCKER_CLI_BUILD=1
    export IMAGE_TAG="${IMAGE_TAG:-$(date +%Y%m%d-%H%M%S)}"

    DOCKER_COMPOSE build --parallel

    log_ok "镜像构建完成: tag=$IMAGE_TAG"
}

# -----------------------------------------------------------------------------
# 启动服务
# -----------------------------------------------------------------------------
start_services() {
    log_info "启动 $ENV 环境..."
    cd "$PROJECT_DIR"

    # 加载环境变量
    set -a
    source .env
    set +a
    export ENV=$ENV
    export IMAGE_TAG=${IMAGE_TAG:-latest}

    # 创建网络（如果不存在）
    docker network inspect cmdb-backend >/dev/null 2>&1 || docker network create cmdb-backend
    docker network inspect cmdb-frontend >/dev/null 2>&1 || docker network create cmdb-frontend
    docker network inspect cmdb-monitoring >/dev/null 2>&1 || docker network create cmdb-monitoring

    # 启动基础服务（DB / Cache / 图库）
    log_info "启动数据库和中间件..."
    DOCKER_COMPOSE -p "$STACK_NAME-$ENV" up -d --no-deps --wait postgres neo4j redis

    # 等待数据库就绪（增加重试机制）
    log_info "等待数据库健康检查..."
    local retries=0
    while ! DOCKER_COMPOSE -p "$STACK_NAME-$ENV" exec -T postgres pg_isready -U cmdb >/dev/null 2>&1; do
        retries=$((retries + 1))
        if [[ $retries -gt 30 ]]; then
            log_error "PostgreSQL 启动超时"
            exit 1
        fi
        sleep 2
    done
    log_ok "PostgreSQL 已就绪"

    # 启动 API 和任务队列
    log_info "启动 API 服务和任务队列..."
    DOCKER_COMPOSE -p "$STACK_NAME-$ENV" up -d --no-deps --wait cmdb-api celery-worker celery-beat

    # 启动前端
    log_info "启动 Web 前端..."
    DOCKER_COMPOSE -p "$STACK_NAME-$ENV" up -d --no-deps --wait cmdb-web

    # 启动监控栈
    log_info "启动监控栈（Prometheus + Grafana + Loki）..."
    DOCKER_COMPOSE -p "$STACK_NAME-$ENV" up -d --no-deps --wait prometheus grafana loki promtail

    # 启动 Agent（可选，生产环境可能需要单独部署到目标主机）
    if [[ "$ENV" != "prod" ]]; then
        log_info "启动采集 Agent..."
        DOCKER_COMPOSE -p "$STACK_NAME-$ENV" up -d --no-deps cmdb-agent
    fi

    log_ok "所有服务已启动"
}

# -----------------------------------------------------------------------------
# 健康检查
# -----------------------------------------------------------------------------
health_check() {
    log_info "执行健康检查..."

    local services=("cmdb-api:8000/health" "cmdb-web:80/health")
    local failed=0

    for svc in "${services[@]}"; do
        IFS=':' read -r host path <<< "$svc"
        if curl -fsS "http://$host/$path" >/dev/null 2>&1; then
            log_ok "$host 健康"
        else
            log_error "$host 未通过健康检查"
            failed=$((failed + 1))
        fi
    done

    # 检查 Grafana
    if curl -fsS "http://grafana:3000/api/health" >/dev/null 2>&1; then
        log_ok "Grafana 健康"
    else
        log_warn "Grafana 健康检查未通过（可能在初始化）"
    fi

    if [[ $failed -gt 0 ]]; then
        log_warn "$failed 个服务未通过检查，请查看日志: DOCKER_COMPOSE -p $STACK_NAME-$ENV logs -f"
        return 1
    fi

    log_ok "所有核心服务健康检查通过"
}

# -----------------------------------------------------------------------------
# 打印访问信息
# -----------------------------------------------------------------------------
print_access_info() {
    echo ""
    echo "============================================================================="
    echo -e "${GREEN}                    CMDB 系统 $ENV 环境部署完成${NC}"
    echo "============================================================================="
    echo "  🔍 API 文档:     http://localhost:${API_PORT:-8000}/docs"
    echo "  🌐 Web 前端:     http://localhost:${WEB_PORT:-80}"
    echo "  📊 Prometheus:   http://localhost:${PROM_PORT:-9090}"
    echo "  📈 Grafana:      http://localhost:${GRAFANA_PORT:-3000}  (admin/${GRAFANA_PASS:-admin})"
    echo "  📝 Loki:         http://localhost:${LOKI_PORT:-3100}"
    echo "  📦 Neo4j Browser: http://localhost:${NEO4J_HTTP_PORT:-7474}"
    echo "============================================================================="
    echo "  📋 常用命令:"
    echo "     查看日志:   DOCKER_COMPOSE -p $STACK_NAME-$ENV logs -f [service]"
    echo "     查看状态:   DOCKER_COMPOSE -p $STACK_NAME-$ENV ps"
    echo "     扩容服务:   DOCKER_COMPOSE -p $STACK_NAME-$ENV up -d --scale cmdb-api=3"
    echo "============================================================================="
    echo ""
}

# -----------------------------------------------------------------------------
# 飞书通知（如果配置了 Webhook）
# -----------------------------------------------------------------------------
notify_feishu() {
    local webhook="${FEISHU_WEBHOOK:-}"
    if [[ -z "$webhook" ]]; then
        return 0
    fi

    local env_emoji=""
    case "$ENV" in
        dev)  env_emoji="👷" ;;
        test) env_emoji="🧪" ;;
        prod) env_emoji="🚀" ;;
    esac

    local json_payload=$(cat <<EOF
{
    "msg_type": "interactive",
    "card": {
        "config": {"wide_screen_mode": true},
        "header": {
            "title": {"tag": "plain_text", "content": "${env_emoji} CMDB 部署通知"},
            "template": "${ENV_COLOR:-green}"
        },
        "elements": [
            {"tag": "div", "text": {"tag": "lark_md", "content": "**环境**: ${ENV}\n**时间**: $(date '+%Y-%m-%d %H:%M:%S')\n**状态**: ✅ 部署成功"}},
            {"tag": "hr"},
            {"tag": "div", "text": {"tag": "lark_md", "content": "- API: http://localhost:${API_PORT:-8000}\n- Web: http://localhost:${WEB_PORT:-80}\n- Grafana: http://localhost:${GRAFANA_PORT:-3000}"}}
        ]
    }
}
EOF
)

    curl -s -X POST "$webhook" \
        -H "Content-Type: application/json" \
        -d "$json_payload" >/dev/null 2>&1 || true
}

# =============================================================================
# 主流程
# =============================================================================
main() {
    echo "============================================================================="
    echo "                    CMDB 部署脚本 v1.0"
    echo "============================================================================="

    if [[ "$CLEAN_FLAG" == true ]]; then
        clean_environment
        exit 0
    fi

    check_prerequisites
    build_images
    start_services
    health_check
    print_access_info
    notify_feishu

    log_ok "部署流程执行完毕"
}

main "$@"
