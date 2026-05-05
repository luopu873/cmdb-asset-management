"""Tests for async database utilities."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from cmdb_api.core.database import get_db


class TestDatabase:
    @pytest.mark.asyncio
    async def test_get_db_is_async_generator(self) -> None:
        """get_db should yield an AsyncSession instance."""
        gen = get_db()
        session = await gen.__anext__()
        assert isinstance(session, AsyncSession)
        # Exhaust the generator to avoid RuntimeWarning.
        try:
            await gen.__anext__()
        except StopAsyncIteration:
            pass
