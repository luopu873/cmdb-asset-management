-- =============================================================================
-- CMDB 数据库初始化脚本
-- 由运维总监提供，具体业务表结构由数据总监负责定义
-- =============================================================================

-- 延伸模块
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";      -- 模糊搜索
CREATE EXTENSION IF NOT EXISTS "btree_gin";    -- GIN 索引

-- 审计日志表（基础，业务表格由数据总监定义）
CREATE TABLE IF NOT EXISTS audit_logs (
    id          BIGSERIAL PRIMARY KEY,
    operation   VARCHAR(50) NOT NULL,          -- 操作类型: CREATE/UPDATE/DELETE/LOGIN/LOGOUT
    object_type VARCHAR(100) NOT NULL,         -- 对象类型: CI/Relation/User/Config
    object_id   VARCHAR(255),                  -- 对象ID
    user_id     VARCHAR(100) NOT NULL,         -- 操作人ID
    username    VARCHAR(255),                  -- 操作人姓名
    ip_address  INET,                          -- IP地址
    user_agent  TEXT,                          -- 浏览器UA
    before_data JSONB,                         -- 变更前数据
    after_data  JSONB,                         -- 变更后数据
    diff        JSONB,                         -- 差异内容
    request_id  VARCHAR(100),                  -- 请求跟踪ID
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    duration_ms INTEGER                        -- 操作耗时(ms)
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_audit_logs_user ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_object ON audit_logs(object_type, object_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_logs_operation ON audit_logs(operation);
CREATE INDEX IF NOT EXISTS idx_audit_logs_request ON audit_logs(request_id);

-- 系统配置表
CREATE TABLE IF NOT EXISTS system_configs (
    id          SERIAL PRIMARY KEY,
    config_key  VARCHAR(255) UNIQUE NOT NULL,
    config_value TEXT,
    description VARCHAR(500),
    is_encrypted BOOLEAN DEFAULT FALSE,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- 定时任务执行日志
CREATE TABLE IF NOT EXISTS job_execution_logs (
    id          BIGSERIAL PRIMARY KEY,
    job_name    VARCHAR(255) NOT NULL,
    job_type    VARCHAR(50),                   -- discovery/sync/backup/report
    status      VARCHAR(20),                   -- pending/running/success/failed
    start_time  TIMESTAMPTZ,
    end_time    TIMESTAMPTZ,
    duration_ms INTEGER,
    result      JSONB,
    error_msg   TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_job_logs_name ON job_execution_logs(job_name);
CREATE INDEX IF NOT EXISTS idx_job_logs_status ON job_execution_logs(status);
CREATE INDEX IF NOT EXISTS idx_job_logs_time ON job_execution_logs(start_time);

-- 插入默认配置（如果不存在）
INSERT INTO system_configs (config_key, config_value, description)
VALUES
    ('system.name', 'CMDB资产管理系统', '系统名称'),
    ('system.version', '1.0.0', '系统版本'),
    ('discovery.default_interval', '300', '默认自动发现间隔(秒)'),
    ('discovery.timeout', '30', '采集超时时间(秒)'),
    ('security.password_min_length', '8', '密码最小长度'),
    ('security.login_max_retries', '5', '登录最大重试次数'),
    ('security.session_timeout', '7200', 'Session超时时间(秒)')
ON CONFLICT (config_key) DO NOTHING;
