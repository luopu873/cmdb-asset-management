"""Pydantic schemas for CI Relationship resources."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RelationBase(BaseModel):
    """Common relation fields."""

    relation_type: str = Field(..., min_length=1, max_length=64)
    source_ci_id: UUID
    target_ci_id: UUID
    properties: dict[str, Any] = Field(default_factory=dict)
    description: Optional[str] = Field(default=None, max_length=500)
    is_directed: bool = True


class RelationCreate(RelationBase):
    """Payload for creating a new relation."""

    pass


class RelationUpdate(BaseModel):
    """Payload for partial update of a relation."""

    properties: Optional[dict[str, Any]] = None
    description: Optional[str] = Field(default=None, max_length=500)


class RelationResponse(RelationBase):
    """Full relation representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime
