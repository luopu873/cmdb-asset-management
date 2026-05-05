"""REST API routes for CI and CIType resources.

All endpoints are prefixed with ``/api/v1/cis`` and return structured
JSON responses. Pagination, filtering, and sorting helpers will be
added in a follow-up iteration.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from cmdb_api.core.database import get_db
from cmdb_api.schemas.ci import (
    CICreate,
    CIListResponse,
    CIResponse,
    CITypeCreate,
    CITypeResponse,
    CITypeUpdate,
    CIUpdate,
)
from cmdb_api.services.ci_service import CIService, CITypeService

router = APIRouter(prefix="/api/v1/cis", tags=["CI Management"])

DbDep = Annotated[AsyncSession, Depends(get_db)]


# ---------------------------------------------------------------------------
# CIType endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/types",
    response_model=CITypeResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new CI type",
)
async def create_citype(db: DbDep, data: CITypeCreate) -> CITypeResponse:
    """Register a new CI type definition (e.g. server, switch, database).

    The ``attribute_schema`` JSON field defines what attributes instances
    of this type are allowed to carry.
    """
    ci_type = await CITypeService.create(db, data)
    return CITypeResponse.model_validate(ci_type)


@router.get(
    "/types/{ci_type_id}",
    response_model=CITypeResponse,
    summary="Get a CI type by ID",
)
async def get_citype(db: DbDep, ci_type_id: str) -> CITypeResponse:
    """Return a single CI type definition including its attribute schema."""
    ci_type = await CITypeService.get_by_id(db, ci_type_id)
    return CITypeResponse.model_validate(ci_type)


@router.patch(
    "/types/{ci_type_id}",
    response_model=CITypeResponse,
    summary="Update a CI type",
)
async def update_citype(
    db: DbDep, ci_type_id: str, data: CITypeUpdate
) -> CITypeResponse:
    """Partially update a CI type's metadata or attribute schema."""
    ci_type = await CITypeService.update(db, ci_type_id, data)
    return CITypeResponse.model_validate(ci_type)


# ---------------------------------------------------------------------------
# CI endpoints
# ---------------------------------------------------------------------------

@router.post(
    "",
    response_model=CIResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new CI",
)
async def create_ci(db: DbDep, data: CICreate) -> CIResponse:
    """Create a configuration item instance.

    The payload must reference an existing CI type via ``ci_type_id``
    and provide a globally unique ``unique_name``.
    """
    ci = await CIService.create(db, data)
    return CIResponse.model_validate(ci)


@router.get(
    "/{ci_id}",
    response_model=CIResponse,
    summary="Get a CI by ID",
)
async def get_ci(db: DbDep, ci_id: UUID) -> CIResponse:
    """Return a single CI including its dynamic attributes."""
    ci = await CIService.get_by_id(db, ci_id)
    return CIResponse.model_validate(ci)


@router.patch(
    "/{ci_id}",
    response_model=CIResponse,
    summary="Update a CI",
)
async def update_ci(db: DbDep, ci_id: UUID, data: CIUpdate) -> CIResponse:
    """Partially update a CI's attributes, status, or lifecycle state."""
    ci = await CIService.update(db, ci_id, data)
    return CIResponse.model_validate(ci)


@router.delete(
    "/{ci_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a CI",
)
async def delete_ci(db: DbDep, ci_id: UUID) -> None:
    """Soft-delete a CI by its UUID."""
    await CIService.delete(db, ci_id)
