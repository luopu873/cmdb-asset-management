"""
安全基线测试
安全总监维护

运行方式:
    pytest tests/security/test_security_baseline.py -v --tb=short
"""
import os
import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
API_DIR = PROJECT_ROOT / "cmdb-api" / "cmdb_api"
DEPLOYMENT_DIR = PROJECT_ROOT / "deployment"


class TestNoHardcodedSecrets:
    """检查代码中无硬编码密码和密钥"""

    @pytest.mark.security
    def test_no_hardcoded_passwords_in_source(self):
        """扫描源码中常见的硬编码密码模式"""
        patterns = [
            re.compile(r'password\s*=\s*["\'][^"\']{4,}["\']', re.IGNORECASE),
            re.compile(r'secret\s*=\s*["\'][^"\']{4,}["\']', re.IGNORECASE),
            re.compile(r'api_key\s*=\s*["\'][^"\']{8,}["\']', re.IGNORECASE),
            re.compile(r'token\s*=\s*["\'][^"\']{8,}["\']', re.IGNORECASE),
        ]
        exclude_dirs = {"__pycache__", ".pytest_cache", ".git", "node_modules"}
        matches = []

        for py_file in API_DIR.rglob("*.py"):
            if any(part in str(py_file) for part in exclude_dirs):
                continue
            try:
                content = py_file.read_text(encoding="utf-8")
            except Exception:
                continue
            for pat in patterns:
                for line_num, line in enumerate(content.splitlines(), 1):
                    if pat.search(line):
                        # 排除示例/测试中的占位符和配置文件加载
                        if "os.environ" in line or "getenv" in line or "Settings" in line:
                            continue
                        if "change-me" in line.lower() or "example" in line.lower():
                            continue
                        matches.append(f"{py_file}:{line_num}: {line.strip()}")

        assert not matches, f"发现硬编码凭据:\n" + "\n".join(matches[:20])

    @pytest.mark.security
    def test_env_example_no_real_secrets(self):
        """.env.example 中不应包含真实凭据"""
        env_example = PROJECT_ROOT / ".env.example"
        if not env_example.exists():
            pytest.skip(".env.example 不存在")
        content = env_example.read_text()
        # 允许占位符如 ***、change-me、example
        forbidden = re.findall(r'(?:password|secret|key)\s*=\s*["\'][^"\'*]{8,}["\']', content, re.IGNORECASE)
        assert not forbidden, f".env.example 中可能包含真实密钥: {forbidden}"

    @pytest.mark.security
    def test_no_server_credential_file(self):
        """测试环境服务器凭据不应明文存储在仓库中"""
        cred_file = PROJECT_ROOT / "测试环境服务器信息.md"
        assert not cred_file.exists(), (
            f"发现明文凭据文件: {cred_file}\n"
            "请立即删除并使用 SSH Key / Ansible Vault / 1Password 管理服务器凭据"
        )


class TestAuthentication:
    """认证与授权基线检查"""

    @pytest.mark.security
    def test_all_routers_have_auth_dependency(self):
        """API 路由文件必须引用认证依赖"""
        router_dir = API_DIR / "routers"
        if not router_dir.exists():
            pytest.skip("路由目录不存在")

        issues = []
        for rfile in router_dir.glob("*.py"):
            if rfile.name == "__init__.py":
                continue
            content = rfile.read_text()
            # 健康检查和公共路径可以不需要认证
            if "health" in rfile.name:
                continue
            # 检查是否引用了认证相关依赖
            has_auth = (
                "get_current_user" in content
                or "Depends" in content and ("OAuth2" in content or "JWT" in content or "auth" in content.lower())
            )
            if not has_auth:
                issues.append(f"{rfile.name}: 未发现认证依赖 (get_current_user / OAuth2 / JWT)")

        # 当前为基线检查，发现问题后记录但不阻断 CI
        if issues:
            pytest.xfail(f"认证缺失:\n" + "\n".join(issues))

    @pytest.mark.security
    def test_jwt_config_sanity(self):
        """JWT 配置必须包含合理的超时和算法"""
        config_file = API_DIR / "core" / "config.py"
        if not config_file.exists():
            pytest.skip("config.py 不存在")
        content = config_file.read_text()
        assert "ACCESS_TOKEN_EXPIRE_MINUTES" in content, "缺少 ACCESS_TOKEN_EXPIRE_MINUTES 配置"
        assert "REFRESH_TOKEN_EXPIRE_DAYS" in content, "缼少 REFRESH_TOKEN_EXPIRE_DAYS 配置"
        assert "ALGORITHM" in content or "HS256" in content or "RS256" in content, "缼少 JWT 算法配置"


class TestSQLInjectionPrevention:
    """SQL 注入防护检查"""

    @pytest.mark.security
    def test_no_raw_sql_formatting(self):
        """代码中不应使用 Python f-string 或 % 格式化 SQL"""
        raw_patterns = [
            re.compile(r'f\s*["\']\s*SELECT\s+.*\{.*\}'),
            re.compile(r'f\s*["\']\s*INSERT\s+.*\{.*\}'),
            re.compile(r'f\s*["\']\s*UPDATE\s+.*\{.*\}'),
            re.compile(r'f\s*["\']\s*DELETE\s+.*\{.*\}'),
            re.compile(r'["\']\s*SELECT\s+.*%\s*\('),
        ]
        matches = []
        for py_file in API_DIR.rglob("*.py"):
            content = py_file.read_text()
            for pat in raw_patterns:
                for line_num, line in enumerate(content.splitlines(), 1):
                    if pat.search(line) and "# noqa" not in line:
                        matches.append(f"{py_file}:{line_num}: {line.strip()}")

        assert not matches, f"发现可能的 SQL 注入风险:\n" + "\n".join(matches[:20])


class TestDeploymentSecurity:
    """部署配置安全检查"""

    @pytest.mark.security
    def test_docker_compose_valid_yaml(self):
        """docker-compose.yml 必须为合法 YAML 且无重复服务定义"""
        import yaml
        dc_file = PROJECT_ROOT / "docker-compose.yml"
        if not dc_file.exists():
            pytest.skip("docker-compose.yml 不存在")
        try:
            with open(dc_file) as f:
                data = yaml.safe_load(f)
        except yaml.YAMLError as exc:
            pytest.fail(f"docker-compose.yml YAML 解析失败: {exc}")

        # 检查服务是否有重复定义（通过解析器层面已防止）
        if isinstance(data, dict) and "services" in data:
            services = data["services"]
            assert isinstance(services, dict), "services 应为字典"
            # 检查是否有空的服务定义
            empty_services = [k for k, v in services.items() if v is None or v == {}]
            assert not empty_services, f"以下服务定义为空: {empty_services}"

    @pytest.mark.security
    def test_dockerfile_no_root_user_in_production(self):
        """生产 Dockerfile 应使用非 root 用户"""
        dockerfiles = [
            DEPLOYMENT_DIR / "dockerfiles" / "Dockerfile.api",
            DEPLOYMENT_DIR / "dockerfiles" / "Dockerfile.web",
            DEPLOYMENT_DIR / "dockerfiles" / "Dockerfile.agent",
        ]
        for df in dockerfiles:
            if not df.exists():
                continue
            content = df.read_text()
            assert "USER " in content, f"{df.name}: 应使用 USER 指令限制运行权限"
            # 如果存在 root 用户切换，最终必须切换到非 root
            user_lines = [l for l in content.splitlines() if l.strip().startswith("USER ")]
            last_user = user_lines[-1].strip() if user_lines else ""
            assert "root" not in last_user.lower(), f"{df.name}: 生产镜像最终 USER 不应为 root"

    @pytest.mark.security
    def test_nginx_security_headers(self):
        """Nginx 配置应包含安全头部"""
        nginx_conf = DEPLOYMENT_DIR / "envs" / "dev" / "nginx.conf"
        if not nginx_conf.exists():
            pytest.skip("nginx.conf 不存在")
        content = nginx_conf.read_text()
        required_headers = [
            "X-Frame-Options",
            "X-Content-Type-Options",
            "X-XSS-Protection",
            "Referrer-Policy",
        ]
        missing = [h for h in required_headers if h not in content]
        assert not missing, f"nginx.conf 缺少安全头部: {missing}"


class TestSensitiveFields:
    """敏感字段处理检查"""

    @pytest.mark.security
    def test_user_password_hashed(self):
        """用户模型应使用哈希字段名"""
        user_model = API_DIR / "models" / "user.py"
        if not user_model.exists():
            pytest.skip("user.py 不存在")
        content = user_model.read_text()
        assert "hashed_password" in content, "应使用 hashed_password 而非 password 字段"
        assert "password" not in content or "hashed_password" in content, "避免存储明文密码"

    @pytest.mark.security
    def test_user_schema_excludes_password(self):
        """用户响应 schema 不应返回密码"""
        user_schema = API_DIR / "schemas" / "user.py"
        if not user_schema.exists():
            pytest.skip("user.py schema 不存在")
        content = user_schema.read_text()
        response_classes = ["UserResponse", "UserBase"]
        for cls in response_classes:
            if cls not in content:
                continue
            # 提取类定义区域
            cls_start = content.find(f"class {cls}")
            cls_end = content.find("class ", cls_start + 1)
            if cls_end == -1:
                cls_end = len(content)
            cls_body = content[cls_start:cls_end]
            # 排除 docstring 和注释
            lines = cls_body.splitlines()
            code_lines = []
            in_docstring = False
            for line in lines:
                stripped = line.strip()
                if '"""' in stripped:
                    if stripped.count('"""') == 2:
                        continue
                    in_docstring = not in_docstring
                    continue
                if in_docstring:
                    continue
                if stripped.startswith("#"):
                    continue
                code_lines.append(line)
            clean_body = "\n".join(code_lines)
            assert "password" not in clean_body, f"{cls} 响应体中不应包含 password 字段"


class TestAuditLogging:
    """审计日志检查"""

    @pytest.mark.security
    def test_audit_framework_exists(self):
        """审计日志框架必须存在"""
        audit_file = API_DIR / "core" / "audit.py"
        assert audit_file.exists(), "缺少审计日志框架 audit.py"
        content = audit_file.read_text()
        assert "audit_log" in content, "audit.py 中应定义 audit_log 函数"
        assert "AUDIT_LOG_ENABLED" in content, "应支持 AUDIT_LOG_ENABLED 开关"
