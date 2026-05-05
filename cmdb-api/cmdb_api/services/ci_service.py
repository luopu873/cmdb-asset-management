"""CI and CIType business logic.

Encapsulates CRUD operations, attribute validation against CIType schema,
and soft-delete handling. All mutations emit audit log entries.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cmdb_api.core.audit import AuditAction, AuditTarget, audit_log
from cmdb_api.core.exceptions import ConflictError, NotFoundError, ValidationError
from cmdb_api.models.ci import CI, CIType
from cmdb_api.schemas.ci import CICreate, CITypeCreate, CITypeUpdate, CIUpdate


class CITypeService:
    """Service layer for CI type management."""

    @staticmethod
    async def get_by_id(db: AsyncSession, ci_type_id: str) -> CIType:
        """Fetch a CI type by its string ID.

        Args:
            db: Active async SQLAlchemy session.
            ci_type_id: Primary key of the CI type.

        Returns:
            The CIType instance.

        Raises:
            NotFoundError: If the CI type does not exist.
        """
        result = await db.execute(select(CIType).where(CIType.id == ci_type_id))
        ci_type = result.scalar_one_or_none()
        if ci_type is None:
            raise NotFoundError(resource="CIType", identifier=ci_type_id)
        return ci_type

    @staticmethod
    async def create(db: AsyncSession, data: CITypeCreate) -> CIType:
        """Create a new CI type.

        Args:
            db: Active async SQLAlchemy session.
            data: Validated creation payload.

        Returns:
            The newly created CIType instance.

        Raises:
            ConflictError: If a CI type with the same ID already exists.
        """
        existing = await db.execute(select(CIType).where(CIType.id == data.id))
        if existing.scalar_one_or_none() is not None:
            raise ConflictError(resource="CIType", field="id", value=data.id)

        ci_type = CIType(
            id=data.id,
            name=data.name,
            description=data.description,
            icon=data.icon,
            parent_id=data.parent_id,
            attribute_schema=data.attribute_schema,
        )
        db.add(ci_type)
        await db.flush()

        audit_log(
            action=AuditAction.CREATE,
            target=AuditTarget.CI_TYPE,
            target_id=ci_type.id,
            after={"name": ci_type.name, "schema": ci_type.attribute_schema},
        )
        return ci_type

    @staticmethod
    async def update(db: AsyncSession, ci_type_id: str, data: CITypeUpdate) -> CIType:
        """Partially update a CI type.

        Args:
            db: Active async SQLAlchemy session.
            ci_type_id: Primary key of the CI type to update.
            data: Validated update payload.

        Returns:
            The updated CIType instance.
        """
        ci_type = await CITypeService.get_by_id(db, ci_type_id)
        before: dict[str, Any] = {}
        after: dict[str, Any] = {}

        for field, new_val in data.model_dump(exclude_unset=True).items():
            old_val = getattr(ci_type, field)
            if old_val != new_val:
                before[field] = old_val
                after[field] = new_val
                setattr(ci_type, field, new_val)

        if before:
            audit_log(
                action=AuditAction.UPDATE,
                target=AuditTarget.CI_TYPE,
                target_id=ci_type.id,
                before=before,
                after=after,
            )
        return ci_type


class CIService:
    """Service layer for CI instance management."""

    @staticmethod
    async def get_by_id(db: AsyncSession, ci_id: UUID) -> CI:
        """Fetch a CI by its UUID.

        Args:
            db: Active async SQLAlchemy session.
            ci_id: Primary key of the CI.

        Returns:
            The CI instance.

        Raises:
            NotFoundError: If the CI does not exist or is soft-deleted.
        """
        result = await db.execute(
            select(CI).where(CI.id == ci_id, CI.deleted_at.is_(None))
        )
        ci = result.scalar_one_or_none()
        if ci is None:
            raise NotFoundError(resource="CI", identifier=str(ci_id))
        return ci

    @staticmethod
    async def create(db: AsyncSession, data: CICreate) -> CI:
        """Create a new CI after validating attributes against its type schema.

        Args:
            db: Active async SQLAlchemy session.
            data: Validated creation payload.

        Returns:
            The newly created CI instance.

        Raises:
            NotFoundError: If the referenced CI type does not exist.
            ConflictError: If ``unique_name`` is already taken.
            ValidationError: If attributes violate the CI type schema.
        """
        # Ensure CI type exists.
        await CITypeService.get_by_id(db, data.ci_type_id)

        # Unique name uniqueness check.
        existing = await db.execute(
            select(CI).where(CI.unique_name == data.unique_name, CI.deleted_at.is_(None))
        )
        if existing.scalar_one_or_none() is not None:
            raise ConflictError(
                resource="CI", field="unique_name", value=data.unique_name
            )

        # Deep attribute validation against CIType.attribute_schema.
        ci_type = await CITypeService.get_by_id(db, data.ci_type_id)
        if ci_type.attribute_schema:
            from cmdb_api.core.attribute_validator import validate_attributes
            validate_attributes(data.attributes, ci_type.attribute_schema)

        ci = CI(
            unique_name=data.unique_name,
            display_name=data.display_name,
            ci_type_id=data.ci_type_id,
            attributes=data.attributes,
            status=data.status,
            lifecycle_state=data.lifecycle_state,
            source=data.source,
        )
        db.add(ci)
        await db.flush()

        audit_log(
            action=AuditAction.CREATE,
            target=AuditTarget.CI,
            target_id=str(ci.id),
            after={
                "unique_name": ci.unique_name,
                "type": ci.ci_type_id,
                "attributes": ci.attributes,
            },
        )
        return ci

    @staticmethod
    async def update(db: AsyncSession, ci_id: UUID, data: CIUpdate) -> CI:
        """Partially update a CI.

        Args:
            db: Active async SQLAlchemy session.
            ci_id: Primary key of the CI to update.
            data: Validated update payload.

        Returns:
            The updated CI instance.
        """
        ci = await CIService.get_by_id(db, ci_id)
        before: dict[str, Any] = {}
        after: dict[str, Any] = {}

        dump = data.model_dump(exclude_unset=True)

        # 数据总监: 更新时同步校验 attributes 合规性
        if "attributes" in dump and dump["attributes"]:
            ci_type = await CITypeService.get_by_id(db, ci.ci_type_id)
            if ci_type.attribute_schema:
                from cmdb_api.core.attribute_validator import validate_attributes
                validate_attributes(dump["attributes"], ci_type.attribute_schema)

        for field, new_val in dump.items():
            old_val = getattr(ci, field)
            if old_val != new_val:
                before[field] = old_val
                after[field] = new_val
                setattr(ci, field, new_val)

        if before:
            audit_log(
                action=AuditAction.UPDATE,
                target=AuditTarget.CI,
                target_id=str(ci.id),
                before=before,
                after=after,
            )
        return ci

    @staticmethod
    async def delete(db: AsyncSession, ci_id: UUID) -> None:
        """Soft-delete a CI.

        Args:
            db: Active async SQLAlchemy session.
            ci_id: Primary key of the CI to delete.
        """
        from datetime import datetime, timezone

        ci = await CIService.get_by_id(db, ci_id)
        ci.deleted_at = datetime.now(timezone.utc)

        audit_log(
            action=AuditAction.DELETE,
            target=AuditTarget.CI,
            target_id=str(ci.id),
            before={"deleted_at": None},
            after={"deleted_at": ci.deleted_at.isoformat()},
        )
