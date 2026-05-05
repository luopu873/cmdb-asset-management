"""Celery tasks for report generation and audit log batch shipping."""

from __future__ import annotations

from cmdb_api.core.celery_app import celery_app


@celery_app.task
def generate_asset_report(report_type: str, filters: dict | None = None) -> dict:
    """Generate an asset report asynchronously.

    Args:
        report_type: e.g. 'summary', 'compliance', 'lifecycle'.
        filters: Optional filter criteria.

    Returns:
        Dict with report download URL.
    """
    # TODO: implement report generation
    return {"report_type": report_type, "status": "not_implemented"}


@celery_app.task
def ship_audit_logs() -> dict:
    """Batch ship audit logs to external aggregator (ES/Loki).

    Runs every minute. Ships logs that have not yet been forwarded.

    Returns:
        Dict with shipped count.
    """
    # TODO: implement log shipping
    return {"shipped": 0}
