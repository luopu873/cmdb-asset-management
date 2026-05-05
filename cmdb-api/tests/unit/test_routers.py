"""Unit tests for FastAPI routers.

Uses FastAPI's TestClient to exercise endpoints without a real DB.
DB calls are mocked at the service layer.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from main import app
from cmdb_api.schemas.ci import CIResponse, CITypeResponse

client = TestClient(app)


class TestHealthRouter:
    """Tests for the system health-check endpoint."""

    def test_health_check(self) -> None:
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert "version" in data


class TestCIRouter:
    """Tests for CI and CIType endpoints (prefixed /api/v1/cis)."""

    @patch("cmdb_api.routers.ci.CITypeService.create", new_callable=AsyncMock)
    def test_create_citype(self, mock_create: AsyncMock) -> None:
        mock_create.return_value = CITypeResponse(
            id="server",
            name="Server",
            description="desc",
            icon="AppstoreOutlined",
            parent_id=None,
            attribute_schema={},
            is_active=True,
            created_at="2024-01-01T00:00:00",
            updated_at="2024-01-01T00:00:00",
        )
        payload = {
            "id": "server",
            "name": "Server",
            "description": "desc",
            "attribute_schema": {},
        }
        response = client.post("/api/v1/cis/types", json=payload)
        assert response.status_code == 201
        data = response.json()
        assert data["id"] == "server"
        assert data["name"] == "Server"

    @patch("cmdb_api.routers.ci.CITypeService.get_by_id", new_callable=AsyncMock)
    def test_get_citype(self, mock_get: AsyncMock) -> None:
        mock_get.return_value = CITypeResponse(
            id="server",
            name="Server",
            description="desc",
            icon="AppstoreOutlined",
            parent_id=None,
            attribute_schema={},
            is_active=True,
            created_at="2024-01-01T00:00:00",
            updated_at="2024-01-01T00:00:00",
        )
        response = client.get("/api/v1/cis/types/server")
        assert response.status_code == 200
        assert response.json()["id"] == "server"

    @patch("cmdb_api.routers.ci.CITypeService.get_by_id", new_callable=AsyncMock)
    def test_get_citype_not_found(self, mock_get: AsyncMock) -> None:
        from cmdb_api.core.exceptions import NotFoundError
        mock_get.side_effect = NotFoundError("CIType", "missing")
        response = client.get("/api/v1/cis/types/missing")
        assert response.status_code == 404

    @patch("cmdb_api.routers.ci.CIService.create", new_callable=AsyncMock)
    def test_create_ci(self, mock_create: AsyncMock) -> None:
        mock_create.return_value = CIResponse(
            id=uuid4(),
            ci_type_id="server",
            unique_name="srv-01",
            display_name="Server 01",
            attributes={},
            status="online",
            lifecycle_state="running",
            source="manual",
            managed_by=None,
            created_at="2024-01-01T00:00:00",
            updated_at="2024-01-01T00:00:00",
            deleted_at=None,
        )
        payload = {
            "ci_type_id": "server",
            "unique_name": "srv-01",
            "display_name": "Server 01",
            "attributes": {},
        }
        response = client.post("/api/v1/cis", json=payload)
        assert response.status_code == 201
        assert response.json()["unique_name"] == "srv-01"

    @patch("cmdb_api.routers.ci.CIService.get_by_id", new_callable=AsyncMock)
    def test_get_ci(self, mock_get: AsyncMock) -> None:
        _id = uuid4()
        mock_get.return_value = CIResponse(
            id=_id,
            ci_type_id="server",
            unique_name="srv-01",
            display_name="Server 01",
            attributes={},
            status="online",
            lifecycle_state="running",
            source="manual",
            managed_by=None,
            created_at="2024-01-01T00:00:00",
            updated_at="2024-01-01T00:00:00",
            deleted_at=None,
        )
        response = client.get(f"/api/v1/cis/{_id}")
        assert response.status_code == 200
        assert response.json()["id"] == str(_id)

    @patch("cmdb_api.routers.ci.CIService.get_by_id", new_callable=AsyncMock)
    def test_get_ci_not_found(self, mock_get: AsyncMock) -> None:
        from cmdb_api.core.exceptions import NotFoundError
        mock_get.side_effect = NotFoundError("CI", str(uuid4()))
        response = client.get(f"/api/v1/cis/{uuid4()}")
        assert response.status_code == 404

    @patch("cmdb_api.routers.ci.CIService.update", new_callable=AsyncMock)
    def test_update_ci(self, mock_update: AsyncMock) -> None:
        _id = uuid4()
        mock_update.return_value = CIResponse(
            id=_id,
            ci_type_id="server",
            unique_name="srv-01",
            display_name="Server 01 Updated",
            attributes={},
            status="online",
            lifecycle_state="running",
            source="manual",
            managed_by=None,
            created_at="2024-01-01T00:00:00",
            updated_at="2024-01-01T00:00:00",
            deleted_at=None,
        )
        response = client.patch(f"/api/v1/cis/{_id}", json={"display_name": "Server 01 Updated"})
        assert response.status_code == 200
        assert response.json()["display_name"] == "Server 01 Updated"

    @patch("cmdb_api.routers.ci.CIService.delete", new_callable=AsyncMock)
    def test_delete_ci(self, mock_delete: AsyncMock) -> None:
        _id = uuid4()
        response = client.delete(f"/api/v1/cis/{_id}")
        assert response.status_code == 204
        mock_delete.assert_awaited_once()
