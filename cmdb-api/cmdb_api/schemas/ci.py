"""Pydantic schemas for CI and CIType resources.

All schemas follow the pattern:
  - *Base: shared fields
  - *Create: fields required for creation (POST)
  - *Update: optional fields for partial update (PATCH)
  - *Response: complete representation returned by the API
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# CIType schemas
# ---------------------------------------------------------------------------

class CITypeBase(BaseModel):
    """Common CIType fields."""

    id: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_]+$")
    name: str = Field(..., min_length=1, max_length=128)
    description: Optional[str] = None
    icon: str = Field(default="AppstoreOutlined", max_length=64)
    parent_id: Optional[str] = None
    attribute_schema: dict[str, Any] = Field(default_factory=dict)

    @field_validator("attribute_schema")
    @classmethod
    def _validate_schema(cls, v: dict[str, Any]) -> dict[str, Any]:  # noqa: N805
        """Ensure every attribute entry has a 'type' key."""
        for attr_name, meta in v.items():
            if not isinstance(meta, dict):
                raise ValueError(f"Attribute '{attr_name}' must be a dict")
            if "type" not in meta:
                raise ValueError(
                    f"Attribute '{attr_name}' missing required 'type' field"
                )
        return v


class CITypeCreate(CITypeBase):
    """Payload for creating a new CI type."""

    pass


class CITypeUpdate(BaseModel):
    """Payload for partial update of a CI type."""

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    description: Optional[str] = None
    icon: Optional[str] = Field(default=None, max_length=64)
    attribute_schema: Optional[dict[str, Any]] = None
    is_active: Optional[bool] = None


class CITypeResponse(CITypeBase):
    """Full CIType representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    is_active: bool
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# CI schemas
# ---------------------------------------------------------------------------

class CIBase(BaseModel):
    """Common CI fields."""

    unique_name: str = Field(..., min_length=1, max_length=255)
    display_name: str = Field(..., min_length=1, max_length=255)
    ci_type_id: str = Field(..., min_length=1, max_length=64)
    attributes: dict[str, Any] = Field(default_factory=dict)
    status: str = Field(default="online", pattern=r"^(online|offline|maintenance|retired)$")
    lifecycle_state: str = Field(
        default="running",
        pattern=r"^(procurement|running|maintenance|retired)$",
    )
    source: str = Field(default="manual", pattern=r"^(manual|agent|import)$")


class CICreate(CIBase):
    """Payload for creating a new CI."""

    pass


class CIUpdate(BaseModel):
    """Payload for partial update of a CI."""

    display_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    attributes: Optional[dict[str, Any]] = None
    status: Optional[str] = Field(
        default=None, pattern=r"^(online|offline|maintenance|retired)$"
    )
    lifecycle_state: Optional[str] = Field(
        default=None,
        pattern=r"^(procurement|running|maintenance|retired)$",
    )
    managed_by: Optional[str] = None


class CIResponse(CIBase):
    """Full CI representation returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    managed_by: Optional[str]
    created_at: datetime
    updated_at: datetime
    deleted_at: Optional[datetime]


class CIListResponse(BaseModel):
    """Paginated list of CIs."""

    total: int
    page: int
    page_size: int
    items: list[CIResponse]
