"""Smoke tests for Pydantic schemas.

Simply instantiating each schema ensures forward-ref / type annotations
are valid and default values behave as expected.
"""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

import pytest

from cmdb_api.schemas.ci import (
    CICreate,
    CIResponse,
    CITypeCreate,
    CITypeResponse,
    CITypeUpdate,
    CIUpdate,
)
from cmdb_api.schemas.relation import (
    RelationCreate,
    RelationResponse,
    RelationUpdate,
)
from cmdb_api.schemas.user import (
    RoleCreate,
    RoleResponse,
    UserCreate,
    UserResponse,
    UserUpdate,
)


class TestCISchemas:
    def test_citype_create(self) -> None:
        obj = CITypeCreate(id="server", name="Server")
        assert obj.id == "server"
        assert obj.icon == "AppstoreOutlined"

    def test_citype_update(self) -> None:
        obj = CITypeUpdate(name="Updated")
        assert obj.name == "Updated"
        assert obj.is_active is None

    def test_citype_response(self) -> None:
        obj = CITypeResponse(
            id="server",
            name="Server",
            description=None,
            icon="AppstoreOutlined",
            parent_id=None,
            attribute_schema={},
            is_active=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        assert obj.id == "server"

    def test_ci_create(self) -> None:
        obj = CICreate(
            ci_type_id="server",
            unique_name="srv-01",
            display_name="Server 01",
        )
        assert obj.unique_name == "srv-01"
        assert obj.status == "online"

    def test_ci_update(self) -> None:
        obj = CIUpdate(display_name="Updated")
        assert obj.display_name == "Updated"

    def test_ci_response(self) -> None:
        _id = uuid4()
        obj = CIResponse(
            id=_id,
            ci_type_id="server",
            unique_name="srv-01",
            display_name="Server 01",
            attributes={},
            status="online",
            lifecycle_state="running",
            source="manual",
            managed_by=None,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            deleted_at=None,
        )
        assert obj.id == _id


class TestRelationSchemas:
    def test_relation_create(self) -> None:
        obj = RelationCreate(
            source_ci_id=uuid4(),
            target_ci_id=uuid4(),
            relation_type="depends_on",
        )
        assert obj.relation_type == "depends_on"

    def test_relation_update(self) -> None:
        obj = RelationUpdate(properties={"key": "value"})
        assert obj.properties == {"key": "value"}

    def test_relation_response(self) -> None:
        obj = RelationResponse(
            id=uuid4(),
            source_ci_id=uuid4(),
            target_ci_id=uuid4(),
            relation_type="depends_on",
            properties={},
            description=None,
            is_directed=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        assert obj.relation_type == "depends_on"


class TestUserSchemas:
    def test_user_create(self) -> None:
        obj = UserCreate(
            username="alice",
            email="alice@example.com",
            full_name="Alice",
            password="secret123",
        )
        assert obj.username == "alice"
        assert obj.role_ids == []

    def test_user_update(self) -> None:
        obj = UserUpdate(full_name="Alice Smith")
        assert obj.full_name == "Alice Smith"

    def test_user_response(self) -> None:
        obj = UserResponse(
            id=uuid4(),
            username="alice",
            email="alice@example.com",
            full_name=None,
            department=None,
            is_active=True,
            is_superuser=False,
            last_login=None,
            roles=[],
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        assert obj.username == "alice"

    def test_role_create(self) -> None:
        obj = RoleCreate(name="admin", permissions=["ci:write"])
        assert obj.name == "admin"

    def test_role_response(self) -> None:
        obj = RoleResponse(
            id=uuid4(),
            name="admin",
            description=None,
            permissions=["ci:write"],
            is_builtin=False,
            created_at=datetime.now(),
        )
        assert obj.name == "admin"
