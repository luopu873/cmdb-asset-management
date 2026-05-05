# CMDB 资产管理系统 - 数据字典

文档版本: v1.0
编制: 数据总监 (Hermes_数据总监)
日期: 2026-05-04
状态: 正式版

---

## 一、命名规范

| 层级 | 规范 | 例子 |
|-------|------|-------|
| 数据库表名 | 小写复数、下划线分隔 | `ci_types`, `audit_logs` |
| 数据库列名 | 小写下划线 | `ci_type_id`, `deleted_at` |
| Python 模型类名 | PascalCase | `CIType`, `AuditLog` |
| Python 字段名 | snake_case | `attribute_schema`, `lifecycle_state` |
| API 字段名 | camelCase / snake_case 一致 | 与数据库保持一致 |

---

## 二、核心实体字典

### 2.1 ci_types (配置项类型元模型)

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|---------|------|
| id | VARCHAR(64) | PK | - | 类型标识, 如 `server`, `application` |
| name | VARCHAR(128) | NOT NULL | - | 显示名称 |
| description | TEXT | - | NULL | 类型描述 |
| icon | VARCHAR(64) | - | AppstoreOutlined | 前端图标 |
| parent_id | VARCHAR(64) | FK(ci_types.id) | NULL | 父类型, 支持继承层级 |
| attribute_schema | JSONB | - | {} | 属性约束定义 (JSON Schema Lite) |
| is_active | BOOLEAN | - | TRUE | 是否启用 |
| created_at | TIMESTAMPTZ | - | NOW() | 创建时间 |
| updated_at | TIMESTAMPTZ | - | NOW() | 更新时间 |

**attribute_schema 结构规范:**
```json
{
  "<attr_name>": {
    "type": "string|int|float|bool|enum|list|ip|cidr",
    "required": true,
    "description": "字段说明",
    // type-specific constraints:
    "min_length": 1,      // string
    "max_length": 255,    // string
    "pattern": "^...$",   // string (regex)
    "min": 0,             // int/float
    "max": 100,           // int/float
    "choices": ["a","b"], // enum
    "min_items": 1,       // list
    "max_items": 10,      // list
    "item_type": "string" // list 元素类型
  }
}
```

---

### 2.2 cis (配置项实例)

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|---------|------|
| id | UUID | PK | gen_random_uuid() | 全局唯一标识 |
| unique_name | VARCHAR(255) | NOT NULL, UQ* | - | 资产唯一编码, 如 `srv-bj-001` |
| display_name | VARCHAR(255) | NOT NULL | - | 显示名称 |
| ci_type_id | VARCHAR(64) | FK(ci_types.id), NOT NULL | - | 所属类型 |
| attributes | JSONB | - | {} | 动态属性值 (由 attribute_schema 约束) |
| status | VARCHAR(32) | - | online | online / offline / maintenance / retired |
| lifecycle_state | VARCHAR(32) | - | running | procurement / running / maintenance / retired |
| source | VARCHAR(64) | - | manual | manual / agent / import |
| managed_by | UUID | FK(users.id) | NULL | 负责人 |
| created_at | TIMESTAMPTZ | - | NOW() | 创建时间 |
| updated_at | TIMESTAMPTZ | - | NOW() | 更新时间 |
| deleted_at | TIMESTAMPTZ | - | NULL | 软删除标记 (NULL=未删除) |

> **唯一性说明**: `unique_name` 采用 **Partial Unique Index**
> (`ix_cis_unique_name_active`) 仅在 `deleted_at IS NULL` 时生效,
> 避免软删除后无法重复创建同名资产。

---

### 2.3 relations (CI 关系)

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|---------|------|
| id | UUID | PK | gen_random_uuid() | 关系标识 |
| relation_type | VARCHAR(64) | NOT NULL | - | 关系类型, 如 `DEPENDS_ON`, `HOSTED_ON` |
| source_ci_id | UUID | FK(cis.id), NOT NULL | - | 起点 CI |
| target_ci_id | UUID | FK(cis.id), NOT NULL | - | 终点 CI |
| properties | JSONB | - | {} | 关系边属性 |
| description | TEXT | - | NULL | 关系描述 |
| is_directed | BOOLEAN | - | TRUE | 是否有向 |
| created_at | TIMESTAMPTZ | - | NOW() | 创建时间 |
| updated_at | TIMESTAMPTZ | - | NOW() | 更新时间 |

> **去重约束**: `(relation_type, source_ci_id, target_ci_id)` 唯一
> 确保同一对 CI 之间不存在重复同类型关系。

---

### 2.4 users (用户)

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|---------|------|
| id | UUID | PK | gen_random_uuid() | 用户标识 |
| username | VARCHAR(128) | NOT NULL, UQ | - | 登录名 |
| email | VARCHAR(255) | NOT NULL, UQ | - | 邮箱 |
| hashed_password | VARCHAR(255) | NOT NULL | - | bcrypt 哈希 |
| full_name | VARCHAR(128) | - | NULL | 姓名 |
| department | VARCHAR(128) | - | NULL | 部门 |
| is_active | BOOLEAN | - | TRUE | 是否启用 |
| is_superuser | BOOLEAN | - | FALSE | 超级管理员 |
| last_login | TIMESTAMPTZ | - | NULL | 最后登录 |
| created_at | TIMESTAMPTZ | - | NOW() | 创建时间 |
| updated_at | TIMESTAMPTZ | - | NOW() | 更新时间 |

---

### 2.5 roles (角色)

| 字段名 | 类型 | 约束 | 默认值 | 说明 |
|--------|------|------|---------|------|
| id | UUID | PK | gen_random_uuid() | 角色标识 |
| name | VARCHAR(64) | NOT NULL, UQ | - | 角色名 |
| description | VARCHAR(255) | - | NULL | 描述 |
| permissions | JSONB | - | [] | 权限列表 |
| is_builtin | BOOLEAN | - | FALSE | 内置角色标记 (不可删除) |
| created_at | TIMESTAMPTZ | - | NOW() | 创建时间 |

---

### 2.6 user_roles (用户-角色关联)

| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| user_id | UUID | PK, FK(users.id) | 用户 |
| role_id | UUID | PK, FK(roles.id) | 角色 |

---

### 2.7 audit_logs (审计日志 - SQL 初始化)

| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | BIGSERIAL | PK | 日志 ID |
| operation | VARCHAR(50) | NOT NULL | CREATE / UPDATE / DELETE / LOGIN / LOGOUT |
| object_type | VARCHAR(100) | NOT NULL | CI / Relation / User / Config |
| object_id | VARCHAR(255) | - | 对象 ID |
| user_id | VARCHAR(100) | NOT NULL | 操作人 ID |
| username | VARCHAR(255) | - | 操作人姓名 |
| ip_address | INET | - | IP 地址 |
| user_agent | TEXT | - | UA |
| before_data | JSONB | - | 变更前 |
| after_data | JSONB | - | 变更后 |
| diff | JSONB | - | 差异 |
| request_id | VARCHAR(100) | - | 请求追踪 ID |
| created_at | TIMESTAMPTZ | - | 操作时间 |
| duration_ms | INTEGER | - | 耗时(ms) |

---

### 2.8 system_configs (系统配置 - SQL 初始化)

| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | SERIAL | PK | ID |
| config_key | VARCHAR(255) | NOT NULL, UQ | 配置键 |
| config_value | TEXT | - | 配置值 |
| description | VARCHAR(500) | - | 描述 |
| is_encrypted | BOOLEAN | - | 是否加密 |
| created_at | TIMESTAMPTZ | - | 创建时间 |
| updated_at | TIMESTAMPTZ | - | 更新时间 |

---

### 2.9 job_execution_logs (任务执行日志 - SQL 初始化)

| 字段名 | 类型 | 约束 | 说明 |
|--------|------|------|------|
| id | BIGSERIAL | PK | ID |
| job_name | VARCHAR(255) | NOT NULL | 任务名 |
| job_type | VARCHAR(50) | - | discovery / sync / backup / report |
| status | VARCHAR(20) | - | pending / running / success / failed |
| start_time | TIMESTAMPTZ | - | 开始时间 |
| end_time | TIMESTAMPTZ | - | 结束时间 |
| duration_ms | INTEGER | - | 耗时 |
| result | JSONB | - | 结果 |
| error_msg | TEXT | - | 错误信息 |
| created_at | TIMESTAMPTZ | - | 创建时间 |

---

## 三、关系图谱 (ER 概览)

```
+----------------+       +----------------+       +----------------+
|   ci_types     |<|-----|      cis       |------>|    users       |
|(self-ref FK)   |  1:N  |                |  N:1  |                |
+----------------+       +----------------+       +----------------+
         |                      /    \\                      |
         |                     /      \\                     |
         |              (outgoing)  (incoming)              |
         |                   /          \\                   |
         |                  /            \\                  |
         |           +-------------------------+             |
         |           |       relations         |             |
         |           | (source_ci / target_ci) |             |
         |           +-------------------------+             |
         |                                                   |
         |                    +----------------+             |
         +------------------->|  attributes    |             |
                              | (JSONB, schema)|             |
                              +----------------+             |
                                                             |
+----------------+       +----------------+                 |
|     roles      |<-----|   user_roles    |-----------------+
+----------------+  M:N  +----------------+
```

---

## 四、数据质量规则 (DQR)

| 规则编号 | 适用实体 | 规则描述 | 严重级别 |
|-----------|----------|----------|----------|
| DQR-001 | CI | unique_name 在未删除状态下必须唯一 | 阻断 |
| DQR-002 | CI | attributes 必须通过 CIType.attribute_schema 校验 | 阻断 |
| DQR-003 | CI | ci_type_id 必须对应一个存在且启用的 CIType | 阻断 |
| DQR-004 | Relation | source_ci_id 与 target_ci_id 不能相同 (禁止自环) | 警告 |
| DQR-005 | Relation | 两端 CI 必须都未被软删除 | 阻断 |
| DQR-006 | User | email 必须符合 RFC 5322 格式 | 阻断 |
| DQR-007 | User | 删除用户时必须清理其 managed_by 的 CI | 警告 |
| DQR-008 | CIType | parent_id 不能形成环路 (检查器待实现) | 阻断 |

---

## 五、索引清单

| 索引名 | 实体 | 列 | 类型 | 目的 |
|--------|------|-----|------|------|
| ix_ci_types_name | ci_types | name | B-tree | 按名称搜索 |
| ix_ci_types_is_active | ci_types | is_active | B-tree | 筛选启用状态 |
| ix_cis_ci_type_id | cis | ci_type_id | B-tree | 按类型统计 |
| ix_cis_status | cis | status | B-tree | 按状态筛选 |
| ix_cis_lifecycle_state | cis | lifecycle_state | B-tree | 按生命周期筛选 |
| ix_cis_deleted_at | cis | deleted_at | B-tree | 软删除查询 |
| ix_cis_unique_name_active | cis | unique_name | Partial Unique | 未删除唯一性 |
| ix_relations_relation_type | relations | relation_type | B-tree | 按类型查询 |
| ix_relations_source | relations | source_ci_id | B-tree | 出度查询 |
| ix_relations_target | relations | target_ci_id | B-tree | 入度查询 |
| uix_relation_unique | relations | (type, src, tgt) | Unique | 去重 |

---

## 六、数据生命周期策略

| 数据类型 | 保留策略 | 备份频率 | 清理触发条件 |
|----------|----------|----------|--------------|
| 审计日志 (audit_logs) | 90天热数据 + 1年冷存储 | 每日增量 | 超过 365天自动迁移至 S3/MinIO |
| 任务日志 (job_execution_logs) | 30天 | 每周全量 | 超过 30天自动删除 |
| 已删除 CI (deleted_at IS NOT NULL) | 永久保留 | 随全量 | 超过 180天物理删除 (可配置) |
| Neo4j 关系镜像 | 与 PostgreSQL 一致 | 实时同步 | 不一致时自动重建 |
