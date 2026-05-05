"""CMDB API application entry-point.

Bootstraps the FastAPI application with:
- Structured logging (structlog)
- Global exception handlers
- OpenAPI metadata
- Health-check endpoint
- Modular router inclusion
- Lifecycle management for Redis/Neo4j connections
"""

from __future__ import annotations

import logging
import sys

import structlog
from fastapi import FastAPI, status
from fastapi.responses import JSONResponse

from cmdb_api.core.config import get_settings
from cmdb_api.core.exceptions import CMDBException, cmdb_exception_handler
from cmdb_api.core.neo4j_client import close_neo4j_driver
from cmdb_api.core.redis import close_redis_pool
from cmdb_api.routers import ci, health, relation

settings = get_settings()


# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def configure_logging() -> None:
    """Configure structured JSON logging for production or pretty console for dev."""
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
    ]

    if settings.ENVIRONMENT == "dev":
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(),
        ]
    else:
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Redirect stdlib logging through structlog.
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=logging.INFO,
    )


configure_logging()
logger = structlog.get_logger()

# ---------------------------------------------------------------------------
# FastAPI factory
# ---------------------------------------------------------------------------

def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Configuration Management Database (CMDB) REST API",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
    )

    # Global exception handling.
    app.add_exception_handler(CMDBException, cmdb_exception_handler)

    # Routers.
    app.include_router(health.router, tags=["System"])
    app.include_router(ci.router)
    app.include_router(relation.router)

    @app.on_event("startup")
    async def _startup() -> None:
        logger.info("app_starting", environment=settings.ENVIRONMENT)

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        logger.info("app_stopping")
        await close_redis_pool()
        await close_neo4j_driver()

    return app


app = create_app()
