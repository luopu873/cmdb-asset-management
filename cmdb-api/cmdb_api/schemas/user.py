"""Pydantic schemas for User and Role resources."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RoleBase(BaseModel):
    """Common role fields."""

    name: str = Field(..., min_length=1, max_length=64)
    description: Optional[str] = Field(default=None, max_length=255)
    permissions: list[str] = Field(default_factory=list)


class RoleCreate(RoleBase):
    """Payload for creating a role."""

    pass


class RoleResponse(RoleBase):
    """Full role representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_builtin: bool
    created_at: datetime


class UserBase(BaseModel):
    """Common user fields (no secrets)."""

    username: str = Field(..., min_length=3, max_length=128)
    email: EmailStr
    full_name: Optional[str] = Field(default=None, max_length=128)
    department: Optional[str] = Field(default=None, max_length=128)
    is_active: bool = True


class UserCreate(UserBase):
    """Payload for creating a user."""

    password: str = Field(..., min_length=8, max_length=128)
    role_ids: list[UUID] = Field(default_factory=list)


class UserUpdate(BaseModel):
    """Payload for partial update of a user."""

    email: Optional[EmailStr] = None
    full_name: Optional[str] = Field(default=None, max_length=128)
    department: Optional[str] = Field(default=None, max_length=128)
    is_active: Optional[bool] = None
    role_ids: Optional[list[UUID]] = None


class UserResponse(UserBase):
    """Full user representation (no password hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_superuser: bool
    last_login: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    roles: list[RoleResponse]


class UserLogin(BaseModel):
    """Credentials for authentication."""

    username: str
    password: str


class TokenResponse(BaseModel):
    """JWT token pair returned on successful login."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
