"""Async Neo4j driver management.

Neo4j serves as the graph database for CI relationship topology,
impact analysis, and shortest-path queries. PostgreSQL remains the
source of truth for CI metadata and attributes.

Dual-write consistency strategy (see architecture_design_v1.md):
  1. Write to PostgreSQL first (transactional).
  2. Emit async background task to sync the change to Neo4j.
  3. Reconciliation job repairs drift every 5 minutes.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from neo4j import AsyncDriver, AsyncGraphDatabase

from cmdb_api.core.config import get_settings

_settings = get_settings()

_neo4j_driver: AsyncDriver | None = None


async def get_neo4j_driver() -> AsyncDriver:
    """Return the global Neo4j async driver, creating it if necessary."""
    global _neo4j_driver  # noqa: PLW0603
    if _neo4j_driver is None:
        _neo4j_driver = AsyncGraphDatabase.driver(
            _settings.NEO4J_URI,
            auth=(_settings.NEO4J_USER, _settings.NEO4J_PASSWORD),
        )
    return _neo4j_driver


async def close_neo4j_driver() -> None:
    """Close the global Neo4j driver."""
    global _neo4j_driver  # noqa: PLW0603
    if _neo4j_driver is not None:
        await _neo4j_driver.close()
        _neo4j_driver = None


@asynccontextmanager
async def neo4j_session() -> AsyncGenerator[Any, None]:
    """Yield a Neo4j async session within a context manager.

    Example::

        async with neo4j_session() as session:
            result = await session.run(
                "MATCH (n:CI {unique_id: $uid}) RETURN n",
                uid=ci_unique_id,
            )
            record = await result.single()
    """
    driver = await get_neo4j_driver()
    session = driver.session()
    try:
        yield session
    finally:
        await session.close()


async def verify_neo4j_connectivity() -> bool:
    """Ping Neo4j to confirm the driver can establish a connection."""
    try:
        driver = await get_neo4j_driver()
        await driver.verify_connectivity()
        return True
    except Exception:
        return False
