# CMDB 安全审计报告 v1.0

**审计角色:** 安全总监 (Hermes_安全总监)
**审计日期:** 2026-05-04
**审计范围:** CMDB 资产管理系统全栈 (API / Web / Agent / Deployment / CI-CD)
**审计依据:** 等保2.0 三级 / ISO27001:2022 / OWASP Top 10 2021

---

## 执行摘要

本次审计发现 **4项 P0 阻断级安全问题**、**9项 P1 高优先级问题** 及若干中低风险项。
当前系统**不可直接投入测试环境**，必须在修复 P0 问题后方可继续部署。

---

## 一、P0 阻断级问题（立即修复）

| # | 问题 | 风险描述 | 影响 | 修复建议 |
|---|------|---------|------|---------|
| P0-1 | **API 零认证** | `cmdb_api/routers/ci.py` 所有端点均未配置 `Depends` 认证依赖，任何人可无限制调用 CRUD 接口 | 数据泄露、资产篡改、系统破坏 | 立即实现 JWT OAuth2 认证中间件，为所有路由添加 `get_current_user` 依赖 |
| P0-2 | **docker-compose.yml 格式损坏** | 第86-91行存在重复定义 (`REDIS_URL`, `NEO4J_URI` 等)，导致 docker-compose 解析失败 | 部署阻断、服务无法启动 | 删除重复行，验证 `docker-compose config` 通过 |
| P0-3 | **服务器凭据明文泄露** | `测试环境服务器信息.md` 明文记录 IP/用户名/密码，且未加入 `.gitignore`，存在 Git 历史泄露风险 | 服务器被入侵、横向移动、数据泄露 | 立即删除该文件并清理 Git 历史；改用 SSH Key / Ansible Vault / 1Password 管理凭据 |
| P0-4 | **Agent 空壳** | `cmdb-agent/__init__.py` 为空，采集 Agent 无实际代码，但部署配置中已启用 Agent 服务 | 无法实施 Agent 白名单、采集链路不可信 | 实现 Agent 最小可用版本，或从部署编排中移除 |

---

## 二、P1 高优先级问题（24小时内修复）

| # | 问题 | 风险描述 | 修复建议 |
|---|------|---------|---------|
| P1-1 | **默认/弱密码** | `.env.example`、`deployment/.env.example`、docker-compose 中硬编码 `cmdb_secret`、`neo4j_secret`、`admin/admin` | 强制生产环境密码长度 >=16，含大小写+数字+符号；所有密码通过 Vault/SealedSecret 注入 |
| P1-2 | **Redis 无认证** | Redis 容器未配置 `requirepass`，且端口映射到宿主机 | 添加 Redis 密码；生产环境关闭端口映射，仅后端网络访问 |
| P1-3 | **审计日志无持久化** | `audit.py` 仅通过 structlog 输出 stdout，容器重启即丢失 | 接入 Loki 或写入 PostgreSQL 审计表；保留 >=180 天 |
| P1-4 | **API 无限流** | FastAPI 未配置速率限制，存在 DDoS / 暴力破解风险 | 集成 `slowapi` 或 `fastapi-limiter`，按 IP/用户限流 |
| P1-5 | **数据库端口暴露** | PostgreSQL 5432、Neo4j 7474/7687 均映射到宿主机 | 生产环境删除所有数据库端口映射，仅容器网络内访问 |
| P1-6 | **Grafana 默认密码** | `GF_SECURITY_ADMIN_PASSWORD` 默认值为 `admin` | 强制首次登录修改密码；生产环境接入 SSO/OAuth |
| P1-7 | **部署脚本自动复制弱密码模板** | `deploy.sh` 在 `.env` 缺失时自动复制 `.env.example`（含默认密码） | 部署脚本检测到默认密码时立即终止并告警 |
| P1-8 | **缺少 HTTPS/TLS** | 全链路无 TLS 配置，API 和 Web 均为 HTTP | 生产环境强制 HTTPS；Nginx 配置 SSL 证书；API 启用 HSTS |
| P1-9 | **FastAPI 安全中间件缺失** | 无 CORS 限制、TrustedHost、HTTPSRedirect、GZip 压缩（API 层） | 添加 `CORSMiddleware`（白名单模式）、`TrustedHostMiddleware`；生产环境关闭 docs/redoc |

---

## 三、P2 中优先级问题（3天内修复）

| # | 问题 | 风险描述 | 修复建议 |
|---|------|---------|---------|
| P2-1 | **CI 属性无深度校验** | `attributes` JSON 字段接受任意结构，无 schema 校验 | 在 `CIService.create/update` 中按 `CIType.attribute_schema` 做 JSON Schema 校验 |
| P2-2 | **前端代码缺失** | `cmdb-web/src/` 为空目录，无法评估 XSS/CSRF/前端安全 | 前端实现后补充安全评审 |
| P2-3 | **Nginx 安全头部不全** | 缺少 `Content-Security-Policy`、`Strict-Transport-Security`、`Permissions-Policy` | 补充完整安全头部 |
| P2-4 | **Secret Key 校验过弱** | `config.py` 仅检查是否为 `change-me-in-production`，无强度校验 | 增加长度和复杂度校验，生产环境 <16 字符拒绝启动 |
| P2-5 | **Health 检查伪造** | `readiness()` 返回固定 `True`，无法真实反映依赖健康状态 | 实现真实的数据库/Redis/Neo4j 连接探测 |

---

## 四、合规差距分析

### 等保2.0 三级要求

| 控制点 | 要求 | 现状 | 差距 |
|--------|------|------|------|
| 身份鉴别 | 双因素认证、口令复杂度、登录失败处理 | 无认证 | **重大差距** |
| 访问控制 | 基于角色的权限控制、最小权限原则 | 有 RBAC 模型但未实施 | **重大差距** |
| 安全审计 | 审计记录生成、存储、保护 | 有审计框架但无持久化 | **中等差距** |
| 数据保密性 | 传输加密、存储加密 | 无 TLS，敏感字段未加密 | **重大差距** |
| 数据完整性 | 数据校验、防篡改 | 软删除有审计，但无完整性校验 | **轻微差距** |

### ISO27001:2022 控制项

| 控制项 | 描述 | 符合度 |
|--------|------|--------|
| A.5.17 认证信息 | 密码生命周期管理 | 0% |
| A.8.5 安全身份验证 | 安全登录程序 | 0% |
| A.8.12 数据防泄露 | 防止数据泄露 | 20% |
| A.8.16 监控活动 | 网络/系统监控 | 40% |
| A.8.28 安全编码 | 安全开发实践 | 30% |

---

## 五、安全门禁建议

建议在 `QUALITY_GATE.md` 中新增以下安全门禁项：

```
| 安全扫描 (bandit) | 高危=0, 中危<=2 | 必项 |
| 依赖漏洞 (safety/pip-audit) | 高危=0 | 必项 |
| 容器镜像扫描 (trivy) | 高危=0 | 必项 |
| 密钥扫描 (gitleaks/truffleHog) | 泄露=0 | 必项 |
| .env 默认密码检查 | 通过 | 必项 |
| API 认证覆盖率 | 100% 端点需认证 | 必项 |
```

---

## 六、立即行动项

1. [ ] **今日内**: 删除 `测试环境服务器信息.md` 并清理 Git 历史
2. [ ] **今日内**: 修复 `docker-compose.yml` 重复行
3. [ ] **24h内**: 为 API 所有路由添加 JWT 认证依赖
4. [ ] **24h内**: 更新所有默认密码为强密码，部署脚本增加密码强度检查
5. [ ] **本周内**: 实现审计日志持久化到 PostgreSQL
6. [ ] **本周内**: 添加 API 限流中间件
7. [ ] **本周内**: 生产环境移除数据库端口映射，启用 HTTPS

---

**安全总监签字:** Hermes_安全总监
**下次审计:** 修复 P0 问题后 72 小时内进行复测
