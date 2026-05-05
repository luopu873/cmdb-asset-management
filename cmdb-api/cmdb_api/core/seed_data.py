"""Default CIType seed data.

Provides the foundational CI type definitions required for a fresh CMDB
installation.  Run via ``python -m cmdb_api.core.seed_data`` or invoke
``seed_ci_types`` from an admin CLI.

Data Director: 默认 CIType 种子数据定义
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# Default CIType definitions
# ---------------------------------------------------------------------------

DEFAULT_CI_TYPES: list[dict[str, Any]] = [
    {
        "id": "server",
        "name": "服务器",
        "description": "物理或虚拟计算资源",
        "icon": "ServerOutlined",
        "parent_id": None,
        "attribute_schema": {
            "hostname": {
                "type": "string",
                "required": True,
                "min_length": 1,
                "max_length": 255,
                "description": "主机名",
            },
            "ip": {
                "type": "ip",
                "required": True,
                "description": "主 IP 地址",
            },
            "os": {
                "type": "enum",
                "required": True,
                "choices": ["Linux", "Windows", "FreeBSD", "AIX", "Solaris"],
                "description": "操作系统",
            },
            "cpu_cores": {
                "type": "int",
                "required": False,
                "min": 1,
                "max": 1024,
                "description": "CPU 核数",
            },
            "memory_gb": {
                "type": "int",
                "required": False,
                "min": 1,
                "max": 4096,
                "description": "内存大小(GB)",
            },
            "disk_gb": {
                "type": "int",
                "required": False,
                "min": 1,
                "description": "磁盘容量(GB)",
            },
            "idc": {
                "type": "string",
                "required": False,
                "max_length": 128,
                "description": "所属机房",
            },
            "rack": {
                "type": "string",
                "required": False,
                "max_length": 64,
                "description": "机柜编号",
            },
        },
    },
    {
        "id": "network_device",
        "name": "网络设备",
        "description": "交换机、路由器、防火墙等网络设施",
        "icon": "ApartmentOutlined",
        "parent_id": None,
        "attribute_schema": {
            "hostname": {
                "type": "string",
                "required": True,
                "min_length": 1,
                "max_length": 255,
                "description": "设备名称",
            },
            "management_ip": {
                "type": "ip",
                "required": True,
                "description": "管理 IP",
            },
            "device_type": {
                "type": "enum",
                "required": True,
                "choices": ["switch", "router", "firewall", "load_balancer", "vpn_gateway"],
                "description": "设备类型",
            },
            "vendor": {
                "type": "string",
                "required": False,
                "max_length": 128,
                "description": "厂商",
            },
            "model": {
                "type": "string",
                "required": False,
                "max_length": 128,
                "description": "型号",
            },
            "firmware_version": {
                "type": "string",
                "required": False,
                "max_length": 64,
                "description": "固件版本",
            },
            "ports": {
                "type": "int",
                "required": False,
                "min": 1,
                "max": 512,
                "description": "端口数量",
            },
        },
    },
    {
        "id": "application",
        "name": "应用系统",
        "description": "运行在服务器上的业务应用",
        "icon": "AppstoreOutlined",
        "parent_id": None,
        "attribute_schema": {
            "app_name": {
                "type": "string",
                "required": True,
                "min_length": 1,
                "max_length": 255,
                "description": "应用名称",
            },
            "app_code": {
                "type": "string",
                "required": True,
                "pattern": r"^[a-z0-9_-]+$",
                "max_length": 64,
                "description": "应用编码(英文字母、数字、下划线、短横线)",
            },
            "language": {
                "type": "enum",
                "required": False,
                "choices": ["Java", "Python", "Go", "Node.js", "C++", "Rust", "PHP", ".NET"],
                "description": "开发语言",
            },
            "port": {
                "type": "int",
                "required": False,
                "min": 1,
                "max": 65535,
                "description": "监听端口",
            },
            "owner_team": {
                "type": "string",
                "required": False,
                "max_length": 128,
                "description": "负责团队",
            },
            "git_repo": {
                "type": "string",
                "required": False,
                "max_length": 512,
                "description": "Git 仓库地址",
            },
        },
    },
    {
        "id": "database",
        "name": "数据库实例",
        "description": "MySQL、PostgreSQL、Redis 等数据库实例",
        "icon": "DatabaseOutlined",
        "parent_id": None,
        "attribute_schema": {
            "instance_name": {
                "type": "string",
                "required": True,
                "min_length": 1,
                "max_length": 255,
                "description": "实例名称",
            },
            "db_type": {
                "type": "enum",
                "required": True,
                "choices": ["MySQL", "PostgreSQL", "Redis", "MongoDB", "Elasticsearch", "Oracle", "SQLServer"],
                "description": "数据库类型",
            },
            "version": {
                "type": "string",
                "required": False,
                "max_length": 64,
                "description": "版本号",
            },
            "port": {
                "type": "int",
                "required": False,
                "min": 1,
                "max": 65535,
                "description": "服务端口",
            },
            "charset": {
                "type": "string",
                "required": False,
                "max_length": 32,
                "description": "字符集",
            },
            "max_connections": {
                "type": "int",
                "required": False,
                "min": 1,
                "description": "最大连接数",
            },
        },
    },
    {
        "id": "idc",
        "name": "机房",
        "description": "数据中心或机房楼",
        "icon": "BankOutlined",
        "parent_id": None,
        "attribute_schema": {
            "idc_name": {
                "type": "string",
                "required": True,
                "min_length": 1,
                "max_length": 255,
                "description": "机房名称",
            },
            "location": {
                "type": "string",
                "required": False,
                "max_length": 512,
                "description": "地理位置",
            },
            "contact": {
                "type": "string",
                "required": False,
                "max_length": 128,
                "description": "联系人",
            },
            "network_segment": {
                "type": "cidr",
                "required": False,
                "description": "网络段(CIDR)",
            },
        },
    },
]


def get_seed_ci_types() -> list[dict[str, Any]]:
    """Return a deep copy of the default CI type definitions."""
    import copy
    return copy.deepcopy(DEFAULT_CI_TYPES)
