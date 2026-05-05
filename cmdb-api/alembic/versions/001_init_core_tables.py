"""init: core tables

Revision ID: 001
Revises:
Create Date: 2026-05-04 08:00:00.000000+00:00

Data Director: 初始核心表结构迁移
- ci_types: CI 元模型
- cis: CI 实例 (含软删除)
- relations: CI 关系
- users / roles / user_roles: RBAC
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -- ci_types -----------------------------------------------------------
    op.create_table(
        "ci_types",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon", sa.String(64), nullable=True, server_default="AppstoreOutlined"),
        sa.Column("parent_id", sa.String(64), sa.ForeignKey("ci_types.id"), nullable=True),
        sa.Column("attribute_schema", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("is_active", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_ci_types_name", "ci_types", ["name"])
    op.create_index("ix_ci_types_is_active", "ci_types", ["is_active"])

    # -- users --------------------------------------------------------------
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("username", sa.String(128), nullable=False, unique=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(128), nullable=True),
        sa.Column("department", sa.String(128), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column("is_superuser", sa.Boolean(), nullable=True, server_default=sa.false()),
        sa.Column("last_login", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_users_is_active", "users", ["is_active"])

    # -- roles --------------------------------------------------------------
    op.create_table(
        "roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("name", sa.String(64), nullable=False, unique=True),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("permissions", postgresql.JSONB(), nullable=True, server_default="[]"),
        sa.Column("is_builtin", sa.Boolean(), nullable=True, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # -- user_roles (many-to-many) ------------------------------------------
    op.create_table(
        "user_roles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    )

    # -- cis ----------------------------------------------------------------
    op.create_table(
        "cis",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("unique_name", sa.String(255), nullable=False),
        sa.Column("display_name", sa.String(255), nullable=False),
        sa.Column("ci_type_id", sa.String(64), sa.ForeignKey("ci_types.id"), nullable=False),
        sa.Column("attributes", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("status", sa.String(32), nullable=True, server_default="online"),
        sa.Column("lifecycle_state", sa.String(32), nullable=True, server_default="running"),
        sa.Column("source", sa.String(64), nullable=True, server_default="manual"),
        sa.Column("managed_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_cis_ci_type_id", "cis", ["ci_type_id"])
    op.create_index("ix_cis_status", "cis", ["status"])
    op.create_index("ix_cis_lifecycle_state", "cis", ["lifecycle_state"])
    op.create_index("ix_cis_deleted_at", "cis", ["deleted_at"])
    # 数据总监修复: 软删除场景下的 partial unique index
    op.create_index(
        "ix_cis_unique_name_active",
        "cis",
        ["unique_name"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    # -- relations ----------------------------------------------------------
    op.create_table(
        "relations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("uuid_generate_v4()")),
        sa.Column("relation_type", sa.String(64), nullable=False),
        sa.Column("source_ci_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cis.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_ci_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("cis.id", ondelete="CASCADE"), nullable=False),
        sa.Column("properties", postgresql.JSONB(), nullable=True, server_default="{}"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_directed", sa.Boolean(), nullable=True, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_relations_relation_type", "relations", ["relation_type"])
    op.create_index("ix_relations_source", "relations", ["source_ci_id"])
    op.create_index("ix_relations_target", "relations", ["target_ci_id"])
    op.create_unique_constraint(
        "uix_relation_unique",
        "relations",
        ["relation_type", "source_ci_id", "target_ci_id"],
    )


def downgrade() -> None:
    op.drop_table("relations")
    op.drop_table("cis")
    op.drop_table("user_roles")
    op.drop_table("roles")
    op.drop_table("users")
    op.drop_table("ci_types")
