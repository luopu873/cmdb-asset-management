"""
CMDB 测试公共 Fixtures
测试总监维护
"""
import pytest
import os
import sys

# 将项目根目录加入路径
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "cmdb-api"))
sys.path.insert(0, os.path.join(PROJECT_ROOT, "cmdb-agent"))


@pytest.fixture(scope="session")
def base_url():
    """测试目标基础URL"""
    return os.getenv("CMDB_TEST_BASE_URL", "http://localhost:8000")


@pytest.fixture(scope="session")
def test_env():
    """测试环境配置"""
    return {
        "api_host": os.getenv("CMDB_API_HOST", "localhost"),
        "api_port": int(os.getenv("CMDB_API_PORT", "8000")),
        "db_host": os.getenv("CMDB_DB_HOST", "localhost"),
        "db_port": int(os.getenv("CMDB_DB_PORT", "5432")),
        "db_name": os.getenv("CMDB_DB_NAME", "cmdb_test"),
        "db_user": os.getenv("CMDB_DB_USER", "cmdb"),
        "db_pass": os.getenv("CMDB_DB_PASS", "cmdb_test_pass"),
        "neo4j_host": os.getenv("CMDB_NEO4J_HOST", "localhost"),
        "neo4j_port": int(os.getenv("CMDB_NEO4J_PORT", "7687")),
        "redis_host": os.getenv("CMDB_REDIS_HOST", "localhost"),
        "redis_port": int(os.getenv("CMDB_REDIS_PORT", "6379")),
    }


@pytest.fixture(scope="session")
def admin_credentials():
    """管理员账号凭证"""
    return {
        "username": "admin",
        "password": "admin123"
    }


@pytest.fixture(scope="function")
def sample_ci_server():
    """样例CI数据 - 服务器"""
    return {
        # 数据总监修复: 同步修正 fixtures 格式与 API Schema 一致
        "unique_name": "test-server-01",
        "display_name": "测试服务器-01",
        "ci_type_id": "server",
        "attributes": {
            "hostname": "test-server-01",
            "ip": "192.168.1.100",
            "os": "Linux",
            "cpu_cores": 8,
            "memory_gb": 32,
            "idc": "北京机房A"
        },
        "status": "online",
        "lifecycle_state": "running",
        "source": "manual"
    }


@pytest.fixture(scope="function")
def sample_ci_network():
    """样例CI数据 - 网络设备"""
    return {
        # 数据总监修复: 同步修正 fixtures 格式与 API Schema 一致
        "unique_name": "test-switch-01",
        "display_name": "测试交换机-01",
        "ci_type_id": "network_device",
        "attributes": {
            "hostname": "test-switch-01",
            "management_ip": "192.168.1.1",
            "device_type": "switch",
            "vendor": "Cisco",
        },
        "status": "online",
        "lifecycle_state": "running",
        "source": "manual"
    }


@pytest.fixture(scope="function")
def sample_relation():
    """样例关系数据"""
    return {
        # 数据总监修复: 关系字段与 API Schema 一致，注意 source/target 应为 UUID 格式
        "source_ci_id": "550e8400-e29b-41d4-a716-446655440000",
        "target_ci_id": "550e8400-e29b-41d4-a716-446655440001",
        "relation_type": "DEPENDS_ON",
        "description": "应用依赖于数据库",
        "properties": {},
        "is_directed": True
    }
