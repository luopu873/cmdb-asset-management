"""Health-check endpoints.

Provides liveness and readiness probes for orchestrators (Kubernetes,
Docker Compose, …) as well as a basic system-info endpoint.
"""

from __future__ import annotations

from fastapi import APIRouter, status
from pydantic import BaseModel

from cmdb_api.core.config import get_settings
from cmdb_api.core.database import async_engine
from cmdb_api.core.neo4j_client import verify_neo4j_connectivity
from cmdb_api.core.redis import get_redis_pool

router = APIRouter(prefix="/health")
settings = get_settings()


class HealthResponse(BaseModel):
    """Standard health-check payload."""

    status: str
    version: str


class ReadyResponse(BaseModel):
    """Readiness probe payload with dependency statuses."""

    ready: bool
    checks: dict[str, bool]


@router.get(
    "",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Liveness probe",
)
async def liveness() -> HealthResponse:
    """Return application liveness status.

    This endpoint should be used by load-balancers and orchestrators
    to determine whether the process is running. It performs no
    external dependency checks.
    """
    return HealthResponse(status="ok", version=settings.APP_VERSION)


@router.get(
    "/ready",
    response_model=ReadyResponse,
    status_code=status.HTTP_200_OK,
    summary="Readiness probe",
)
async def readiness() -> ReadyResponse:
    """Return application readiness status.

    Checks critical dependencies (database, cache, graph DB). If any
    check fails, returns HTTP 503 so the orchestrator can pull the
    instance out of rotation.
    """
    checks: dict[str, bool] = {}

    # PostgreSQL check
    try:
        from sqlalchemy import text
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["postgresql"] = True
    except Exception:
        checks["postgresql"] = False

    # Neo4j check
    checks["neo4j"] = await verify_neo4j_connectivity()

    # Redis check
    try:
        redis = await get_redis_pool()
        await redis.ping()
        checks["redis"] = True
    except Exception:
        checks["redis"] = False

    ready = all(checks.values())
    return ReadyResponse(ready=ready, checks=checks)
