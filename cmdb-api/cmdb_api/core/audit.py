"""Audit logging utilities.

All mutations to CI entities, relations, or user permissions should be
logged through ``audit_log`` so that compliance and incident-response
workflows have a complete, append-only trail.

In production the log sink is typically sent to a structured log
aggregator (e.g. Elasticsearch, Loki) via the ``structlog`` pipeline.
"""

from __future__ import annotations

import time
from contextvars import ContextVar
from enum import Enum
from typing import Any, Optional

import structlog

from cmdb_api.core.config import get_settings

logger = structlog.get_logger("audit")

# Context-local request state injected by middleware.
_request_ctx: ContextVar[dict[str, Any] | None] = ContextVar("audit_request", default=None)


class AuditAction(str, Enum):
    """Canonical set of auditable actions."""

    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    EXPORT = "EXPORT"
    IMPORT = "IMPORT"
    DISCOVERY_RUN = "DISCOVERY_RUN"
    PERMISSION_CHANGE = "PERMISSION_CHANGE"


class AuditTarget(str, Enum):
    """Categories of auditable resources."""

    CI = "CI"
    CI_TYPE = "CI_TYPE"
    RELATION = "RELATION"
    USER = "USER"
    ROLE = "ROLE"
    DISCOVERY_TASK = "DISCOVERY_TASK"
    CHANGE_TICKET = "CHANGE_TICKET"


def set_request_context(
    *,
    user_id: Optional[str] = None,
    username: Optional[str] = None,
    client_ip: Optional[str] = None,
    request_id: Optional[str] = None,
) -> None:
    """Store request-scoped identity info for downstream audit logs.

    Called by authentication / request-id middleware on every incoming
    HTTP request.
    """
    _request_ctx.set(
        {
            "user_id": user_id,
            "username": username,
            "client_ip": client_ip,
            "request_id": request_id,
        }
    )


def audit_log(
    action: AuditAction,
    target: AuditTarget,
    target_id: Optional[str] = None,
    *,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """Emit a structured audit log entry.

    Args:
        action: What happened (create, update, delete, …).
        target: What kind of resource was affected.
        target_id: Unique identifier of the affected resource.
        before: Snapshot of the resource before the change (for updates/deletes).
        after: Snapshot of the resource after the change (for creates/updates).
        extra: Arbitrary additional context (e.g. discovery task parameters).
    """
    settings = get_settings()
    if not settings.AUDIT_LOG_ENABLED:
        return

    ctx = _request_ctx.get() or {}

    event: dict[str, Any] = {
        "event": "audit_event",
        "timestamp": time.time(),
        "action": action.value,
        "target": target.value,
        "target_id": target_id,
        "user_id": ctx.get("user_id"),
        "username": ctx.get("username"),
        "client_ip": ctx.get("client_ip"),
        "request_id": ctx.get("request_id"),
        "before": before,
        "after": after,
    }
    if extra:
        event["extra"] = extra

    # Strip None values to keep logs compact.
    event = {k: v for k, v in event.items() if v is not None}

    logger.info(**event)
