# =============================================================================
# CMDB Web - Vue3 + Nginx 前端 Dockerfile
# 运维总监提供 | 多阶段构建
# =============================================================================

# -----------------------------------------------------------------------------
# 阶段 1: 构建
# -----------------------------------------------------------------------------
FROM node:20-alpine AS builder

WORKDIR /app

# 安装 pnpm（或 npm/yarn，根据项目实际情况调整）
RUN npm install -g pnpm

# 复制依赖并安装
COPY package.json pnpm-lock.yaml* ./
RUN pnpm install

# 复制源代码并构建
COPY . .
ARG API_BASE_URL=/api
ENV VITE_API_BASE_URL=${API_BASE_URL}
RUN pnpm run build

# -----------------------------------------------------------------------------
# 阶段 2: 生产运行（Nginx 非 root 模式）
# -----------------------------------------------------------------------------
FROM nginx:1.25-alpine AS production

# 安装安全头部模块
RUN apk add --no-cache curl \
    && addgroup -g 1001 -S cmdb \
    && adduser -u 1001 -S cmdb -G cmdb \
    && mkdir -p /var/cache/nginx /var/log/nginx /run/nginx \
    && chown -R cmdb:cmdb /var/cache/nginx /var/log/nginx /run/nginx /usr/share/nginx/html /etc/nginx/conf.d

# 复制自定义 Nginx 配置
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf

# 复制构建产物
COPY --from=builder /app/dist /usr/share/nginx/html
RUN chown -R cmdb:cmdb /usr/share/nginx/html

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -fsS http://localhost:8080/health || exit 1

EXPOSE 8080

USER cmdb

CMD ["nginx", "-g", "daemon off;","-c","/etc/nginx/nginx.conf"]
