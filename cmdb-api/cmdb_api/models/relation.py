"""CI relationship ORM model.

Stores typed, directional relationships between CIs. The actual graph
traversal and topology analytics are backed by Neo4j, but this table
serves as the durable, queryable mirror for reporting and bulk exports.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import ForeignKey, Index, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cmdb_api.core.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Relation(Base):
    """A directional relationship between two CIs.

    Examples:
        (Server)-[:LOCATED_IN]->(IDC)
        (Application)-[:DEPENDS_ON]->(Database)
        (Database)-[:HOSTED_ON]->(Server)
    """

    __tablename__ = "relations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    relation_type: Mapped[str] = mapped_column(
        String(64), nullable=False, index=True
    )
    source_ci_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cis.id"), nullable=False
    )
    target_ci_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cis.id"), nullable=False
    )
    properties: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, default=dict, comment="Optional key-value metadata on the edge"
    )
    description: Mapped[Optional[str]] = mapped_column(Text)
    is_directed: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        default=_utc_now, onupdate=_utc_now
    )

    source_ci: Mapped["CI"] = relationship(
        "CI",
        foreign_keys=[source_ci_id],
        back_populates="outgoing_relations",
    )
    target_ci: Mapped["CI"] = relationship(
        "CI",
        foreign_keys=[target_ci_id],
        back_populates="incoming_relations",
    )

    __table_args__ = (
        UniqueConstraint(
            "relation_type", "source_ci_id", "target_ci_id",
            name="uix_relation_unique"
        ),
        Index("ix_relations_source", "source_ci_id"),
        Index("ix_relations_target", "target_ci_id"),
    )

    def __repr__(self) -> str:
        return (
            f"<Relation {self.relation_type!r} "
            f"{self.source_ci_id!s} -> {self.target_ci_id!s}>"
        )
