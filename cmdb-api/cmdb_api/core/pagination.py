"""Standardised pagination, filtering, and sorting utilities.

All list endpoints MUST use these helpers to ensure consistent
API behaviour across the CMDB surface area.
"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field
from sqlalchemy import Select, asc, desc
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.expression import ColumnElement

T = TypeVar("T")

DEFAULT_PAGE = 1
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 500


class PaginationParams(BaseModel):
    """Shared pagination query parameters."""

    page: int = Field(default=DEFAULT_PAGE, ge=1)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE)


class SortParams(BaseModel):
    """Shared sorting query parameters."""

    sort_by: str | None = Field(default=None, description="Column name to sort by")
    sort_order: str = Field(default="asc", pattern=r"^(asc|desc)$")


class FilterParams(BaseModel):
    """Shared filtering query parameters (extensible per resource)."""

    q: str | None = Field(default=None, description="Free-text search query")
    status: str | None = Field(default=None, description="Filter by status")
    ci_type_id: str | None = Field(default=None, description="Filter by CI type")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated list response wrapper."""

    total: int
    page: int
    page_size: int
    pages: int
    items: list[T]


def apply_sorting(stmt: Select, sort: SortParams, allowed_columns: dict[str, ColumnElement]) -> Select:
    """Apply sorting to a SQLAlchemy select statement.

    Args:
        stmt: The base select statement.
        sort: Sort parameters from the request.
        allowed_columns: Mapping of sort_by names to SQLAlchemy columns.

    Returns:
        The select statement with ORDER BY applied.
    """
    if sort.sort_by and sort.sort_by in allowed_columns:
        column = allowed_columns[sort.sort_by]
        return stmt.order_by(desc(column) if sort.sort_order == "desc" else asc(column))
    return stmt


async def execute_paginated(
    db: AsyncSession,
    stmt: Select,
    pagination: PaginationParams,
) -> tuple[list[Any], int]:
    """Execute a select statement with pagination and return (items, total_count).

    Args:
        db: Active async SQLAlchemy session.
        stmt: The select statement (should NOT include limit/offset yet).
        pagination: Pagination parameters.

    Returns:
        Tuple of (items_for_current_page, total_matching_rows).
    """
    from sqlalchemy import func, select

    # Count total matching rows.
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_result = await db.execute(count_stmt)
    total = total_result.scalar() or 0

    # Apply pagination.
    offset = (pagination.page - 1) * pagination.page_size
    paginated_stmt = stmt.offset(offset).limit(pagination.page_size)

    result = await db.execute(paginated_stmt)
    items = list(result.scalars().all())
    return items, total


def get_pagination_dependency(
    page: int = Query(DEFAULT_PAGE, ge=1, description="Page number (1-indexed)"),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, description="Items per page"),
) -> PaginationParams:
    """FastAPI dependency for pagination query params."""
    return PaginationParams(page=page, page_size=page_size)


def get_sort_dependency(
    sort_by: str | None = Query(None, description="Column to sort by"),
    sort_order: str = Query("asc", pattern=r"^(asc|desc)$", description="Sort direction"),
) -> SortParams:
    """FastAPI dependency for sort query params."""
    return SortParams(sort_by=sort_by, sort_order=sort_order)
