"""User and Role ORM models.

Implements RBAC with five built-in roles:
  - super_admin  : full access
  - asset_admin  : CI/Relation CRUD + user assignment
  - ops_engineer : read + change ticket creation
  - auditor      : read-only + audit log access
  - readonly     : read-only
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, Column, ForeignKey, Index, JSON, String, Table, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from cmdb_api.core.database import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


# Many-to-many association between users and roles.
user_role_table = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id"), primary_key=True),
    Column("role_id", UUID(as_uuid=True), ForeignKey("roles.id"), primary_key=True),
)


class Role(Base):
    """A named role carrying a set of permissions."""

    __tablename__ = "roles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255))
    permissions: Mapped[list[str]] = mapped_column(
        JSON, default=list, comment="List of permission codenames"
    )
    is_builtin: Mapped[bool] = mapped_column(
        default=False, comment="Built-in roles cannot be deleted"
    )
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)

    users: Mapped[list[User]] = relationship(
        "User", secondary=user_role_table, back_populates="roles"
    )

    def __repr__(self) -> str:
        return f"<Role {self.name!r}>"


class User(Base):
    """An operator or administrator of the CMDB system."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    username: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(128))
    department: Mapped[Optional[str]] = mapped_column(String(128))
    is_active: Mapped[bool] = mapped_column(default=True)
    is_superuser: Mapped[bool] = mapped_column(default=False)
    last_login: Mapped[Optional[datetime]] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        default=_utc_now, onupdate=_utc_now
    )

    roles: Mapped[list[Role]] = relationship(
        "Role", secondary=user_role_table, back_populates="users"
    )
    cis: Mapped[list["CI"]] = relationship(
        "CI", back_populates="owner"
    )

    __table_args__ = (
        Index("ix_users_is_active", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<User {self.username!r}>"
