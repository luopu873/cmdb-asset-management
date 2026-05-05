"""Tests for custom exception classes and handlers."""

from __future__ import annotations

import pytest
from fastapi import Request
from fastapi.responses import JSONResponse

from cmdb_api.core.exceptions import (
    CMDBException,
    ConflictError,
    NotFoundError,
    PermissionDenied,
    ValidationError,
    cmdb_exception_handler,
)


class TestExceptions:
    def test_exception_inheritance(self) -> None:
        assert issubclass(NotFoundError, CMDBException)
        assert issubclass(ConflictError, CMDBException)
        assert issubclass(ValidationError, CMDBException)
        assert issubclass(PermissionDenied, CMDBException)

    def test_not_found_attributes(self) -> None:
        exc = NotFoundError(resource="CI", identifier="123")
        assert "CI '123' not found" in exc.message
        assert exc.status_code == 404
        assert exc.details == {"resource": "CI", "identifier": "123"}

    def test_conflict_attributes(self) -> None:
        exc = ConflictError(resource="CI", field="name", value="srv-01")
        assert "srv-01" in exc.message
        assert exc.status_code == 409

    def test_validation_attributes(self) -> None:
        exc = ValidationError("bad input", field="status")
        assert exc.message == "bad input"
        assert exc.status_code == 422
        assert exc.details == {"field": "status"}

    def test_exception_str(self) -> None:
        exc = NotFoundError(resource="CI", identifier="x")
        assert str(exc) == "CI 'x' not found."

    @pytest.mark.asyncio
    async def test_handler_returns_json_response(self) -> None:
        request = Request(scope={"type": "http", "method": "GET", "path": "/"})
        exc = ValidationError("bad input")
        response = await cmdb_exception_handler(request, exc)
        assert isinstance(response, JSONResponse)
        assert response.status_code == 422
        body = response.body.decode()
        assert "bad input" in body
