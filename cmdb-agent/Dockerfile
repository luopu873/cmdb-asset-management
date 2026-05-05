# =============================================================================
# CMDB Agent - 采集Agent Dockerfile
# 支持 SSH/SNMP/云API 采集，上报 CMDB 主系统
# =============================================================================

FROM python:3.11-slim-bookworm

WORKDIR /app

# 安装系统依赖（SSH、SNMP、ICMP 等网络工具）
RUN apt-get update && apt-get install -y --no-install-recommends \
    sshpass \
    iputils-ping \
    nmap \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -r cmdb && useradd -r -g cmdb cmdb

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY . .

# 创建日志目录
RUN mkdir -p /app/logs /app/config && chown -R cmdb:cmdb /app

USER cmdb

HEALTHCHECK --interval=60s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/health')" || exit 1

EXPOSE 8080

CMD ["python", "-m", "cmdb_agent", "--config", "/app/config/agent.yml"]
