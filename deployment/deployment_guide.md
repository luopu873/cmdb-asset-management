# CMDB 资产管理系统 - 部署手册

> 运维总监出品 | 版本: v1.0 | 更新: 2026-05-04

---

## 一、架构概览

```
┌─────────────────────────────────────────────────────────────────┐
│                      用户接入层                           │
│  ├─────────────────────────────────────────────────────────────────┤
│  │  CMDB Web (Vue3 + Nginx)  :80                      │
│  └─────────────────────────────────────────────────────────────────┘
│                              │
│  ├─────────────────────────────────────────────────────────────────┤
│  │  CMDB API (FastAPI)       :8000                     │
│  └─────────────────────────────────────────────────────────────────┘
│                              │
│  ├─────────────────────────────────────────────────────────────────┤
│  │  Celery Worker / Beat                              │
│  └─────────────────────────────────────────────────────────────────┘
├─────────────────────────────────────────────────────────────────┤
│  │  PostgreSQL 15  :5432  │  Neo4j 5  :7687/:7474      │
│  └────────────────────┘  └───────────────────────┘
│                              │
│  ├─────────────────────────────────────────────────────────────────┤
│  │  Redis 7  :6379  (缓存 / Broker / Session)          │
│  └─────────────────────────────────────────────────────────────────┘
├─────────────────────────────────────────────────────────────────┤
│  │  Prometheus :9090  │  Grafana :3000  │  Loki :3100   │
│  └─────────────────────┘  └─────────────┘  └─────────────┘
└─────────────────────────────────────────────────────────────────┘
```

---

## 二、环境准备

### 2.1 服务器规格要求

| 组件 | CPU | 内存 | 磁盘 | 备注 |
|--------|-----|-------|------|--------|
| Dev/Test | 4核 | 8GB | 50GB | SSD推荐 |
| Prod | 8核 | 16GB | 100GB+ | SSD必须 |

### 2.2 软件依赖

```bash
# 必须安装
docker --version        # >= 24.0
docker-compose --version # >= 2.20

# 建议安装
make
git
curl
jq
```

### 2.3 测试环境服务器

| 节点 | IP | 角色 | 凭证 |
|------|-----|------|------|
| AlmaLinux-01 | 192.168.1.200 | 管理节点 / 部署节点 | luopu / luopu890!@# |
| 目标主机1 | 192.168.1.102 | 被管理节点 | luopu / luopu890!@# |
| 目标主机2 | 192.168.1.103 | 被管理节点 | luopu / luopu890!@# |

---

## 三、部署步骤

### 3.1 获取代码

```bash
git clone <repo-url> /opt/cmdb
cd /opt/cmdb/deployment
```

### 3.2 配置环境变量

```bash
# 复制环境模板
cp .env.example .env

# 编辑 .env，至少修改以下安全相关项:
vim .env

# 生产环境必须替换:
SECRET_KEY=<32位随机字符串>
POSTGRES_PASSWORD=<强密码>
NEO4J_PASSWORD=<强密码>
GRAFANA_PASS=<强密码>
```

### 3.3 执行部署

```bash
# 一键部署（dev 环境，使用已构建的镜像）
./scripts/deploy.sh dev

# 强制重新构建镜像
./scripts/deploy.sh dev --build

# 清理环境（删除容器和数据）
./scripts/deploy.sh dev --clean
```

### 3.4 验证部署

```bash
# 查看运行状态
docker-compose -p cmdb-dev ps

# 查看服务日志
docker-compose -p cmdb-dev logs -f cmdb-api

# API 健康检查
curl http://localhost:8000/health

# Web 访问
curl http://localhost:80/health
```

---

## 四、多环境管理

### 4.1 环境差异

| 特性 | Dev | Test | Prod |
|------|-----|------|------|
| 日志级别 | debug | info | warn |
| 工作进程数 | 1 | 2 | 4+ |
| 数据持久化 | 否（可清理） | 是 | 是+备份 |
| 监控精度 | 30s | 15s | 15s |
| 告警通道 | 日志输出 | 飞书 | 飞书+PagerDuty |
| 访问控制 | 无 | IP白名单 | WAF+SSO |

### 4.2 环境切换

```bash
# Test 环境部署
cp .env.example .env.test
vim .env.test   # 修改端口、密码
ln -sf .env.test .env
./scripts/deploy.sh test --build

# Prod 环境部署（建议使用 CI/CD 自动触发）
cp .env.example .env.prod
vim .env.prod   # 使用强密码和正式地址
ln -sf .env.prod .env
./scripts/deploy.sh prod --build
```

---

## 五、监控与告警

### 5.1 访问地址

| 服务 | URL | 默认凭证 |
|------|-----|----------|
| Grafana | http://localhost:3000 | admin / admin |
| Prometheus | http://localhost:9090 | 无 |
| Loki | http://localhost:3100 | 无 |

### 5.2 预置告警规则

已配置以下告警（见 `monitoring/prometheus/alerts/cmdb-alerts.yml`）：

- **CMDBAPIDown**: API 服务停机超过 1分钟
- **CMDBAPIHighLatency**: P99 响应时间超过 2s
- **CMDBAPIHighErrorRate**: 5xx 错误率超过 1%
- **PostgreSQLHighConnections**: 连接数超过 80
- **RedisHighMemoryUsage**: 内存使用率超过 85%
- **DiscoveryHighFailureRate**: 自动发现失败率超过 10%
- **DiskSpaceLow**: 磁盘空间低于 10%

### 5.3 日志查询（Loki）

```bash
# 查看 API 错误日志
{job="cmdb-api", level="error"}

# 查看特定请求 ID 的日志
{job="cmdb-api", request_id="xxx-xxx"}

# 查看 Nginx 5xx 日志
{job="cmdb-web", status=~"5.."}
```

---

## 六、CI/CD 集成

### 6.1 GitHub Actions

工作流定义见 `.github/workflows/cmdb-cicd.yml`：

```yaml
# 流程概览
Push to main
  → 单元测试 + API测试 + 安全扫描
  → Docker 镜像构建与推送
  → 部署到 Test 环境
  → 等待测试验证
  → 人工审批后部署到 Prod
```

### 6.2 常用命令

```bash
# 扩容 API 实例
docker-compose -p cmdb-prod up -d --scale cmdb-api=3

# 更新单个服务
docker-compose -p cmdb-prod pull cmdb-api
docker-compose -p cmdb-prod up -d --no-deps cmdb-api

# 数据库备份
docker-compose -p cmdb-prod exec postgres pg_dump -U cmdb cmdb > backup_$(date +%F).sql

# 数据库恢复
docker-compose -p cmdb-prod exec -T postgres psql -U cmdb < backup_xxx.sql
```

---

## 七、安全检查清单

- [ ] 生产环境 .env 已使用强密码
- [ ] SECRET_KEY 已替换为 32 位以上随机字符串
- [ ] Docker socket 未暴露到公网
- [ ] Grafana 默认密码已修改
- [ ] 数据库端口未映射到 0.0.0.0（如非必要）
- [ ] API 已配置 HTTPS / TLS
- [ ] 审计日志已启用持久化
- [ ] 定期备份任务已配置
- [ ] 飞书 Webhook 已配置（如需要）

---

## 八、排障指南

| 现象 | 可能原因 | 解决方案 |
|--------|----------|----------|
| API 启动失败 | 数据库未就绪 | 检查 postgres 健康状态 |
| Neo4j 连接超时 | 初始化时间长 | 等待 30-60 秒后重试 |
| 前端访问 502 | API 未启动 | 检查 cmdb-api 日志 |
| Celery 任务未执行 | Redis 未连接 | 检查 REDIS_URL 配置 |
| 日志未聚合 | Promtail 配置错误 | 检查 volumes 挂载路径 |
| 磁盘空间不足 | 日志膨胀 | 执行 docker system prune -a |

---

## 九、联系支持

- **运维总监**: Hermes_运维总监
- **应急响应**: 飞书 @Hermes_总管
- **文档仓库**: /Users/luopu-b/workspace/cmdb/deployment/
