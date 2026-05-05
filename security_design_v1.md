# CMDB 安全设计文档 v1.0

**编制:** 安全总监 (Hermes_安全总监)
**日期:** 2026-05-04
**适用范围:** CMDB 资产管理系统 API / Web / Agent / Infrastructure
**参照标准:** 等保2.0 三级 / ISO27001:2022 / OWASP API Security Top 10

---

## 1. 安全架构概览

```
┌─────────────────────────────────────────────────────────────────────┐
│                        用户 / 管理员 / Agent                           │
│                                                                      │
│  ● OAuth2 + OIDC (可选)    ● API Key (Agent)      ● Basic Auth (内部)   │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                              HTTPS / TLS 1.3
                                    │
┌─────────────────────────────────────────────────────────────────────┐
│                           边缘防御层 (WAF/Nginx)                         │
│                                                                      │
│  ● Rate Limiting        ● IP 白名单        ● DDoS 防护                    │
│  ● WAF 规则              ● Bot 检测       ● Request Size Limit           │
└─────────────────────────────────────────────────────────────────────┘
                                    │
┌─────────────────────────────────────────────────────────────────────┐
│                           应用安全层 (FastAPI)                          │
│                                                                      │
│  ● JWT / OAuth2 认证    ● RBAC 权限控制    ● CORS 策略                │
│  ● API 限流             ● 输入校验       ● 审计日志                   │
│  ● 敏感字段加密         ● 安全头部       ● 错误处理                   │
└─────────────────────────────────────────────────────────────────────┘
                                    │
┌─────────────────────────────────────────────────────────────────────┐
│                           数据安全层 (Data Layer)                       │
│                                                                      │
│  ● PostgreSQL (SSL)     ● Neo4j (TLS)    ● Redis (AUTH + TLS)          │
│  ● 字段级加密            ● 审计日志持久化  ● 备份加密                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 2. 身份认证与授权

### 2.1 认证策略

| 场景 | 方案 | 备注 |
|------|------|------|
| Web 用户登录 | OAuth2 + JWT (Bearer) | Access Token 15min + Refresh Token 7day |
| Agent 采集 | API Key + IP 白名单 | 每个 Agent 独立 Key，可通过管理台重置 |
| 内部服务调用 | mTLS 或服务账号 Token | Celery Worker ↔ API 之间使用内部网络 |

### 2.2 JWT 实现规范

```python
# 示例实现（需开发总监落地）
ALGORITHM = "HS256"          # 生产环境建议 RS256 + JWKS
ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 7
SECRET_KEY:               # 生产环境 >= 64 字节随机字符串，存储于 Vault
```

### 2.3 RBAC 权限模型

已定义五个内置角色：

| 角色 | CI CRUD | 关系管理 | 用户管理 | 审计日志 | 发现任务 |
|------|---------|----------|----------|----------|----------|
| super_admin | ✓ | ✓ | ✓ | ✓ | ✓ |
| asset_admin | ✓ | ✓ | 只读 | 只读 | ✓ |
| ops_engineer | 只读 | 只读 | × | × | 只读 |
| auditor | 只读 | 只读 | 只读 | ✓ | 只读 |
| readonly | 只读 | 只读 | × | × | × |

**实施要求:** 每个 API 端点必须通过 `require_role` 或 `require_permission` 装饰器检查权限。

---

## 3. 数据安全

### 3.1 数据分类

| 级别 | 定义 | 示例字段 | 处理方式 |
|------|------|----------|---------|
| 机密 | 泄露导致重大损失 | 服务器 root 密码、数据库 DSN、TLS 私钥 | AES-256-GCM + 服务端加密，仅解密后使用 |
| 内部 | 公司内部使用 | 业务系统 IP、管理员联系方式 | 传输层 TLS，存储层无需加密 |
| 公开 | 可公开信息 | CI 名称、状态、型号 | 无特殊处理 |

### 3.2 敏感字段加密方案

```python
# 示例：CI attributes 中的敏感字段加密存储
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

class SensitiveFieldEncryption:
    """敏感字段加密服务
    - Key: 32-byte AES key 存储于环境变量 SENSITIVE_DATA_KEY
    - Algorithm: AES-256-GCM
    - Nonce: 12-byte random per encryption
    """
    ...
```

### 3.3 数据库安全

| 项 | 规范 |
|---|------|
| PostgreSQL | 强制 SSL 连接 (`sslmode=require`)，生产环境 `verify-full` |
| Neo4j | 启用 Bolt+TLS (`neo4j+s://`)，禁用 HTTP 端点或限制内网 |
| Redis | 启用 `requirepass`，生产环境启用 TLS (`rediss://`) |
| 备份加密 | 数据库备份文件使用 restic + age 加密 |

---

## 4. 审计与合规

### 4.1 审计日志规范

已实现 `cmdb_api/core/audit.py`，需补充以下持久化策略：

```python
# 生产环境：审计日志双写入
├── PostgreSQL audit_logs 表（主存储）
├── Loki / Elasticsearch（检索分析）
└── S3 定期归档（长期保存 >= 3年）
```

### 4.2 审计日志字段

| 字段 | 说明 | 必填 |
|------|------|------|
| timestamp | ISO8601 UTC 时间戳 | ✓ |
| action | CREATE/UPDATE/DELETE/LOGIN/... | ✓ |
| target | CI/CI_TYPE/USER/ROLE/... | ✓ |
| target_id | 资源 UUID | ✓ |
| user_id | 操作人 UUID | ✓ |
| username | 操作人登录名 | ✓ |
| client_ip | 客户端 IP | ✓ |
| request_id | 请求追踪 ID | ✓ |
| before | 变更前快照 | 可选 |
| after | 变更后快照 | 可选 |

### 4.3 合规报表

| 标准 | 要求 | 工具/方法 |
|------|------|-----------|
| 等保2.0 三级 | 安全物理环境、访问控制、安全审计 | 自测 + 三方测试 |
| ISO27001 A.8 | 身份验证、访问控制、加密 | 内审检查单 |
| OWASP Top 10 | 注入、认证失败、敏感数据泄露 | bandit + semgrep + 人工复审 |

---

## 5. 网络安全

### 5.1 API 防护

| 措施 | 实现 | 备注 |
|------|------|------|
| 速率限制 | `slowapi` / `fastapi-limiter` | 登录: 5次/分钟；普通 API: 100次/分钟；批量: 10次/分钟 |
| 请求体大小 | Nginx `client_max_body_size 10M` | 防止大文件上传攻击 |
| 超时控制 | API 30s / Agent 60s | 防止慢连接耗尽资源 |
| SQL 注入 | SQLAlchemy ORM + 字段验证 | 禁用原生 SQL，必须使用参数化查询 |
| 敏感接口二次认证 | 删除/导出操作需要重新输入密码 | 增加操作门槛 |

### 5.2 容器网络

```yaml
# 生产环境网络分隔示例
networks:
  cmdb-frontend:
    driver: bridge
  cmdb-backend:
    driver: bridge
    internal: true          # 内部网络不可达外网
  cmdb-monitoring:
    driver: bridge
    internal: true
```

### 5.3 Agent 白名单

```python
# Agent 连接验证流程
1. Agent 启动时携带 API_KEY 请求 /agent/register
2. 服务端验证 API_KEY 有效性
3. 检查请求来源 IP 是否在白名单 (AGENT_IP_WHITELIST)
4. 生成临时 mTLS 证书或 Session Token
5. 后续通信使用该 Token + IP 约束
```

---

## 6. 安全开发规范

### 6.1 代码安全门禁

```yaml
# CI/CD 安全阶段
lint:
  - black / isort / flake8
  - mypy 类型检查
  - bandit 安全扫描  (高危=0)
  - safety 依赖漏洞    (高危=0)
  - semgrep 规则扫描   (高危=0)
  - trivy 镜像扫描     (高危=0)
  - gitleaks 密钥检查   (泄露=0)
  - .env 默认密码检查   (通过)
```

### 6.2 密钥管理

| 环境 | 存储方式 |
|------|--------|
| 开发 | `.env` 文件（已在 .gitignore 中） |
| 测试 | GitHub Secrets + 服务器环境变量 |
| 生产 | HashiCorp Vault / Kubernetes SealedSecret |

### 6.3 依赖安全

- 使用 `pip-audit` 替代已停更的 `safety`
- 定期更新基础镜像 (`python:3.11-slim-bookworm`)
- 生产镜像启用非 root 用户 (`USER cmdb`)

---

## 7. 安全事件响应

### 7.1 分级响应

| 级别 | 定义 | 响应时间 | 操作 |
|------|------|----------|------|
| 紧急 | 数据泄露 / 入侵确定 | 15 分钟 | 隔离、断开、通知、证据保全 |
| 高危 | 潜在漏洞可利用 | 4 小时 | 修补、验证、漏洞报告 |
| 中危 | 策略缺陷无法直接利用 | 24 小时 | 计划修复 |
| 低危 | 文档/配置不规范 | 7 天 | 优化整改 |

### 7.2 安全联系人

- 安全总监: Hermes_安全总监
- 运维总监: Hermes_运维总监 (应急响应执行)
- 架构总监: Hermes_架构总监 (技术方案确认)

---

**文档状态:** 草稿
**审批流程:** 安全总监草稿 → 架构总监评审 → 总管批准 → 开发总监落地
