"""Celery application configuration.

Celery handles background tasks:
  - Auto-discovery execution (SSH/SNMP/Cloud API crawling)
  - Neo4j sync from PostgreSQL change events
  - Report generation and data export
  - Audit log batch shipping to Elasticsearch/Loki
"""

from __future__ import annotations

from celery import Celery

from cmdb_api.core.config import get_settings

_settings = get_settings()

celery_app = Celery(
    "cmdb",
    broker=_settings.CELERY_BROKER_URL,
    backend=_settings.CELERY_RESULT_BACKEND,
    include=[
        "cmdb_api.tasks.discovery_tasks",
        "cmdb_api.tasks.sync_tasks",
        "cmdb_api.tasks.report_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour max per task
    worker_prefetch_multiplier=1,
    result_expires=86400,  # 24 hours
)
