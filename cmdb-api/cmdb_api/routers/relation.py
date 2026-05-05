"""REST API routes for CI Relationship resources.

Endpoints are prefixed with ``/api/v1/relations``.
All list endpoints support pagination, filtering, and sorting.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from cmdb_api.core.database import get_db
from cmdb_api.core.pagination import (
    PaginationParams,
    SortParams,
    get_pagination_dependency,
    get_sort_dependency,
)
from cmdb_api.schemas.relation import (
    RelationCreate,
    RelationResponse,
    RelationUpdate,
)

router = APIRouter(prefix="/api/v1/relations", tags=["Relation Management"])

DbDep = Annotated[AsyncSession, Depends(get_db)]
PageDep = Annotated[PaginationParams, Depends(get_pagination_dependency)]
SortDep = Annotated[SortParams, Depends(get_sort_dependency)]


@router.post(
    "",
    response_model=RelationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new CI relation",
)
async def create_relation(db: DbDep, data: RelationCreate) -> RelationResponse:
    """Create a directional relationship between two CIs.

    The relation is first persisted to PostgreSQL, then a Celery
    background task syncs it to Neo4j for graph traversal.
    """
    # TODO: implement relation creation (dev总监)
    raise NotImplementedError("Relation creation pending implementation")


@router.get(
    "",
    response_model=list[RelationResponse],
    summary="List CI relations",
)
async def list_relations(
    db: DbDep,
    page: PageDep,
    sort: SortDep,
    source_ci_id: UUID | None = None,
    target_ci_id: UUID | None = None,
    relation_type: str | None = None,
) -> list[RelationResponse]:
    """List relations with optional filtering by source, target, or type.

    Supports pagination and sorting.
    """
    # TODO: implement relation listing with pagination (dev总监)
    raise NotImplementedError("Relation listing pending implementation")


@router.get(
    "/{relation_id}",
    response_model=RelationResponse,
    summary="Get a relation by ID",
)
async def get_relation(db: DbDep, relation_id: UUID) -> RelationResponse:
    """Return a single relation including its properties."""
    # TODO: implement relation get (dev总监)
    raise NotImplementedError("Relation get pending implementation")


@router.patch(
    "/{relation_id}",
    response_model=RelationResponse,
    summary="Update a relation",
)
async def update_relation(
    db: DbDep, relation_id: UUID, data: RelationUpdate
) -> RelationResponse:
    """Partially update a relation's properties or description."""
    # TODO: implement relation update (dev总监)
    raise NotImplementedError("Relation update pending implementation")


@router.delete(
    "/{relation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a relation",
)
async def delete_relation(db: DbDep, relation_id: UUID) -> None:
    """Delete a relation from both PostgreSQL and Neo4j.

    A Celery background task ensures Neo4j is kept in sync.
    """
    # TODO: implement relation delete (dev总监)
    raise NotImplementedError("Relation delete pending implementation")
