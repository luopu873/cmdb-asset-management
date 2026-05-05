"""Async Redis client management.

Provides a singleton Redis connection pool and FastAPI dependency
for cache, rate-limiting, and Celery broker backend.
"""

from __future__ import annotations

from typing import AsyncGenerator

import redis.asyncio as aioredis
from redis.asyncio import Redis

from cmdb_api.core.config import get_settings

_settings = get_settings()

# Shared Redis connection pool.
_redis_pool: Redis | None = None


async def get_redis_pool() -> Redis:
    """Return the global Redis connection pool, creating it if necessary."""
    global _redis_pool  # noqa: PLW0603
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            str(_settings.REDIS_URL),
            max_connections=_settings.REDIS_POOL_MAX_CONNECTIONS,
            decode_responses=True,
        )
    return _redis_pool


async def close_redis_pool() -> None:
    """Close the global Redis connection pool."""
    global _redis_pool  # noqa: PLW0603
    if _redis_pool is not None:
        await _redis_pool.close()
        _redis_pool = None


async def get_redis() -> AsyncGenerator[Redis, None]:
    """FastAPI dependency that yields a Redis client.

    Usage::

        @router.get("/cache")
        async def get_cache(redis: Redis = Depends(get_redis)):
            ...
    """
    redis = await get_redis_pool()
    try:
        yield redis
    finally:
        pass  # Pool-managed, do not close here.
