"""Configuration Item (CI) ORM models.

Defines the flexible CI type system and concrete CI instances.
CI types are schema definitions (what attributes a Server, Router,
or Application has). CI instances are the actual assets.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Dict, Optional

from sqlalchemy import JSON, ForeignKey, Index, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cmdb_api.core.database import Base

if TYPE_CHECKING:
    from cmdb_api.models.relation import Relation
    from cmdb_api.models.user import User


def _utc_now() -> datetime:
    """Return timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


class CIType(Base):
    """Schema definition for a category of configuration items.

    Example: ``server``, ``network_switch``, ``mysql_instance``.
    The ``attribute_schema`` JSON field stores the per-attribute metadata
    (type, required, constraints, …) so the system can validate CI data
    dynamically without DDL migrations.
    """

    __tablename__ = "ci_types"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    icon: Mapped[Optional[str]] = mapped_column(String(64), default="AppstoreOutlined")
    parent_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("ci_types.id"), nullable=True
    )
    attribute_schema: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        default=dict,
        comment="JSON Schema-like dict describing allowed attributes",
    )
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        default=_utc_now, onupdate=_utc_now
    )

    # Self-referential hierarchy (e.g. host -> server -> physical_server).
    parent: Mapped[CIType | None] = relationship(
        "CIType", remote_side="CIType.id", back_populates="children"
    )
    children: Mapped[list[CIType]] = relationship(
        "CIType", back_populates="parent"
    )
    instances: Mapped[list[CI]] = relationship(
        "CI", back_populates="ci_type", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_ci_types_name", "name"),
        Index("ix_ci_types_is_active", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<CIType {self.id!r} name={self.name!r}>"


class CI(Base):
    """A concrete configuration item instance.

    The ``attributes`` JSON column holds the actual values defined by the
    parent ``CIType.attribute_schema``.  Storing attributes as JSON allows
    the system to support arbitrary CI schemas without altering table DDL.

    Relationship topology is stored in Neo4j; this table is the source of
    truth for metadata and attribute values.
    """

    __tablename__ = "cis"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    unique_name: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    ci_type_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("ci_types.id"), nullable=False
    )
    attributes: Mapped[Dict[str, Any]] = mapped_column(
        JSON, default=dict, comment="Dynamic attribute values"
    )
    status: Mapped[str] = mapped_column(
        String(32), default="online"
    )
    lifecycle_state: Mapped[str] = mapped_column(
        String(32), default="running", comment="procurement/running/maintenance/retired"
    )
    source: Mapped[str] = mapped_column(
        String(64), default="manual", comment="manual/agent/import"
    )
    managed_by: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("users.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        default=_utc_now, onupdate=_utc_now
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        default=None, comment="Soft-delete timestamp"
    )

    ci_type: Mapped[CIType] = relationship("CIType", back_populates="instances")
    owner: Mapped[User | None] = relationship("User", back_populates="cis")
    outgoing_relations: Mapped[list[Relation]] = relationship(
        "Relation",
        foreign_keys="Relation.source_ci_id",
        back_populates="source_ci",
        cascade="all, delete-orphan",
    )
    incoming_relations: Mapped[list[Relation]] = relationship(
        "Relation",
        foreign_keys="Relation.target_ci_id",
        back_populates="target_ci",
    )

    __table_args__ = (
        Index("ix_cis_ci_type_id", "ci_type_id"),
        Index("ix_cis_status", "status"),
        Index("ix_cis_lifecycle_state", "lifecycle_state"),
        Index("ix_cis_deleted_at", "deleted_at"),
        # 数据总监修复: 软删除场景下的 partial unique index
        Index(
            "ix_cis_unique_name_active",
            "unique_name",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<CI id={self.id!s} name={self.display_name!r} "
            f"type={self.ci_type_id!r}>"
        )
