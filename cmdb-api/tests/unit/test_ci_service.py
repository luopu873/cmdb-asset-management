"""Unit tests for CI and CIType services.

Uses an in-memory SQLite async engine so tests run quickly without
requiring a real PostgreSQL instance.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from cmdb_api.core.database import Base
from cmdb_api.core.exceptions import ConflictError, NotFoundError
from cmdb_api.models.ci import CI, CIType
from cmdb_api.schemas.ci import CICreate, CITypeCreate, CITypeUpdate, CIUpdate
from cmdb_api.services.ci_service import CIService, CITypeService

# In-memory async SQLite for fast unit tests.
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="session")
async def engine():
    """Create a shared async engine for the test session."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        future=True,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db(engine) -> AsyncSession:
    """Yield a fresh transactional session for each test."""
    async_session = sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def sample_citype(db: AsyncSession) -> CIType:
    """Create and return a basic CI type for reuse in CI tests."""
    data = CITypeCreate(
        id="server",
        name="Server",
        description="Physical or virtual server",
        attribute_schema={
            "hostname": {"type": "string", "required": True},
            "ip": {"type": "ip", "required": True},
            "os": {"type": "enum", "options": ["Linux", "Windows"]},
        },
    )
    return await CITypeService.create(db, data)


# ---------------------------------------------------------------------------
# CITypeService tests
# ---------------------------------------------------------------------------

class TestCITypeService:
    """Tests for CI type CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_citype_success(self, db: AsyncSession) -> None:
        """Creating a CI type with valid data should succeed."""
        data = CITypeCreate(id="router", name="Router")
        ci_type = await CITypeService.create(db, data)
        assert ci_type.id == "router"
        assert ci_type.name == "Router"
        assert ci_type.is_active is True

    @pytest.mark.asyncio
    async def test_create_citype_duplicate_id(self, db: AsyncSession) -> None:
        """Creating a CI type with a duplicate ID should raise ConflictError."""
        data = CITypeCreate(id="switch", name="Switch")
        await CITypeService.create(db, data)

        with pytest.raises(ConflictError) as exc_info:
            await CITypeService.create(db, data)
        assert exc_info.value.code == "CONFLICT"

    @pytest.mark.asyncio
    async def test_get_citype_by_id_found(self, db: AsyncSession) -> None:
        """Fetching an existing CI type should return it."""
        data = CITypeCreate(id="firewall", name="Firewall")
        created = await CITypeService.create(db, data)

        fetched = await CITypeService.get_by_id(db, "firewall")
        assert fetched.id == created.id
        assert fetched.name == "Firewall"

    @pytest.mark.asyncio
    async def test_get_citype_by_id_not_found(self, db: AsyncSession) -> None:
        """Fetching a non-existent CI type should raise NotFoundError."""
        with pytest.raises(NotFoundError) as exc_info:
            await CITypeService.get_by_id(db, "nonexistent")
        assert exc_info.value.code == "NOT_FOUND"

    @pytest.mark.asyncio
    async def test_update_citype_partial(self, db: AsyncSession) -> None:
        """Patching a subset of fields should update only those fields."""
        data = CITypeCreate(id="lb", name="Load Balancer")
        created = await CITypeService.create(db, data)

        update = CITypeUpdate(name="LoadBalancer v2")
        updated = await CITypeService.update(db, created.id, update)
        assert updated.name == "LoadBalancer v2"
        assert updated.id == "lb"  # unchanged


# ---------------------------------------------------------------------------
# CIService tests
# ---------------------------------------------------------------------------

class TestCIService:
    """Tests for CI instance CRUD operations."""

    @pytest.mark.asyncio
    async def test_create_ci_success(
        self, db: AsyncSession, sample_citype: CIType
    ) -> None:
        """Creating a CI with valid data should succeed."""
        data = CICreate(
            unique_name="srv-web-01",
            display_name="Web Server 01",
            ci_type_id="server",
            attributes={"hostname": "web01", "ip": "10.0.0.1"},
        )
        ci = await CIService.create(db, data)
        assert ci.unique_name == "srv-web-01"
        assert ci.display_name == "Web Server 01"
        assert ci.status == "online"

    @pytest.mark.asyncio
    async def test_create_ci_duplicate_unique_name(
        self, db: AsyncSession, sample_citype: CIType
    ) -> None:
        """Creating a CI with a duplicate unique_name should raise ConflictError."""
        data = CICreate(
            unique_name="srv-db-01",
            display_name="DB Server 01",
            ci_type_id="server",
        )
        await CIService.create(db, data)

        with pytest.raises(ConflictError) as exc_info:
            await CIService.create(db, data)
        assert exc_info.value.code == "CONFLICT"

    @pytest.mark.asyncio
    async def test_create_ci_missing_type(self, db: AsyncSession) -> None:
        """Creating a CI referencing a non-existent type should raise NotFoundError."""
        data = CICreate(
            unique_name="orphan",
            display_name="Orphan CI",
            ci_type_id="does_not_exist",
        )
        with pytest.raises(NotFoundError) as exc_info:
            await CIService.create(db, data)
        assert "CIType" in exc_info.value.message

    @pytest.mark.asyncio
    async def test_get_ci_by_id_found(
        self, db: AsyncSession, sample_citype: CIType
    ) -> None:
        """Fetching an existing CI should return it."""
        data = CICreate(
            unique_name="srv-app-01",
            display_name="App Server 01",
            ci_type_id="server",
        )
        created = await CIService.create(db, data)

        fetched = await CIService.get_by_id(db, created.id)
        assert fetched.id == created.id
        assert fetched.unique_name == "srv-app-01"

    @pytest.mark.asyncio
    async def test_get_ci_by_id_not_found(self, db: AsyncSession) -> None:
        """Fetching a non-existent CI should raise NotFoundError."""
        fake_id = uuid.uuid4()
        with pytest.raises(NotFoundError) as exc_info:
            await CIService.get_by_id(db, fake_id)
        assert exc_info.value.code == "NOT_FOUND"

    @pytest.mark.asyncio
    async def test_get_ci_soft_deleted_excluded(
        self, db: AsyncSession, sample_citype: CIType
    ) -> None:
        """Soft-deleted CIs should not be retrievable by get_by_id."""
        data = CICreate(
            unique_name="srv-temp-01",
            display_name="Temp Server",
            ci_type_id="server",
        )
        created = await CIService.create(db, data)
        await CIService.delete(db, created.id)

        with pytest.raises(NotFoundError):
            await CIService.get_by_id(db, created.id)

    @pytest.mark.asyncio
    async def test_update_ci_partial(
        self, db: AsyncSession, sample_citype: CIType
    ) -> None:
        """Patching a CI should update only provided fields."""
        data = CICreate(
            unique_name="srv-update-01",
            display_name="Update Server",
            ci_type_id="server",
            status="online",
        )
        created = await CIService.create(db, data)

        update = CIUpdate(status="maintenance")
        updated = await CIService.update(db, created.id, update)
        assert updated.status == "maintenance"
        assert updated.display_name == "Update Server"  # unchanged

    @pytest.mark.asyncio
    async def test_delete_ci_soft_delete(
        self, db: AsyncSession, sample_citype: CIType
    ) -> None:
        """Deleting a CI should set deleted_at timestamp."""
        data = CICreate(
            unique_name="srv-del-01",
            display_name="Delete Server",
            ci_type_id="server",
        )
        created = await CIService.create(db, data)
        assert created.deleted_at is None

        await CIService.delete(db, created.id)
        # Refresh from DB to confirm soft delete persisted.
        from sqlalchemy import select
        result = await db.execute(select(CI).where(CI.id == created.id))
        refreshed = result.scalar_one()
        assert refreshed.deleted_at is not None
        assert refreshed.deleted_at <= datetime.now(timezone.utc)
