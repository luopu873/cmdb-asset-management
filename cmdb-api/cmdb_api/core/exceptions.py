"""Application-wide exceptions and FastAPI exception handlers.

All service-layer exceptions inherit from ``CMDBException`` so that
a single handler can convert them into structured JSON error responses.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request, status
from fastapi.responses import JSONResponse


class CMDBException(Exception):
    """Base exception for all CMDB domain errors.

    Attributes:
        message: Human-readable error description.
        status_code: HTTP status code to return.
        code: Machine-readable error code for client branching.
        details: Optional structured detail payload.
    """

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        code: str = "INTERNAL_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details or {}


class NotFoundError(CMDBException):
    """Requested resource does not exist."""

    def __init__(self, resource: str, identifier: str) -> None:
        super().__init__(
            message=f"{resource} '{identifier}' not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
            details={"resource": resource, "identifier": identifier},
        )


class ConflictError(CMDBException):
    """Resource already exists or state conflict."""

    def __init__(self, resource: str, field: str, value: str) -> None:
        super().__init__(
            message=f"{resource} with {field}='{value}' already exists.",
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
            details={"resource": resource, "field": field, "value": value},
        )


class ValidationError(CMDBException):
    """Input failed business validation."""

    def __init__(self, message: str, field: Optional[str] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="VALIDATION_ERROR",
            details={"field": field} if field else {},
        )


class PermissionDenied(CMDBException):
    """User lacks permission for the requested action."""

    def __init__(self, action: str, resource: str) -> None:
        super().__init__(
            message=f"Permission denied: cannot {action} {resource}.",
            status_code=status.HTTP_403_FORBIDDEN,
            code="PERMISSION_DENIED",
            details={"action": action, "resource": resource},
        )


# ---------------------------------------------------------------------------
# FastAPI exception handlers
# ---------------------------------------------------------------------------

async def cmdb_exception_handler(request: Request, exc: CMDBException) -> JSONResponse:  # noqa: ARG001
    """Convert any ``CMDBException`` into a JSON response."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        },
    )
