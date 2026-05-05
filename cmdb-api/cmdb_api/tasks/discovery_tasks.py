"""Celery tasks for auto-discovery operations.

Triggered by:
  - Scheduled cron jobs (periodic discovery)
  - Manual API calls (on-demand discovery)
  - CI change events (re-discovery after updates)
"""

from __future__ import annotations

from cmdb_api.core.celery_app import celery_app


@celery_app.task(bind=True, max_retries=3)
def run_ssh_discovery(self, host: str, credentials: dict) -> dict:  # type: ignore[no-untyped-def]
    """Execute SSH-based discovery for a single host.

    Args:
        host: IP address or hostname.
        credentials: Dict with username, password/private_key.

    Returns:
        Dict containing discovered CI attributes.
    """
    # TODO: implement SSH discovery logic (paramiko + asyncssh)
    return {"host": host, "status": "not_implemented"}


@celery_app.task(bind=True, max_retries=3)
def run_snmp_discovery(self, host: str, community: str) -> dict:  # type: ignore[no-untyped-def]
    """Execute SNMP-based discovery for a network device.

    Args:
        host: IP address.
        community: SNMP community string.

    Returns:
        Dict containing discovered device attributes.
    """
    # TODO: implement SNMP discovery logic (pysnmp)
    return {"host": host, "status": "not_implemented"}


@celery_app.task
def sync_ci_to_neo4j(ci_id: str, operation: str) -> dict:
    """Background task to sync a CI change to Neo4j.

    Args:
        ci_id: UUID of the affected CI.
        operation: One of CREATE, UPDATE, DELETE.

    Returns:
        Dict with sync status.
    """
    # TODO: implement dual-write sync
    return {"ci_id": ci_id, "operation": operation, "status": "not_implemented"}
