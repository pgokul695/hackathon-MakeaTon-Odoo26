"""
Pydantic v2 schemas for User and CustomerProfile models.
"""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.user import UserRole


class CustomerProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    company_name: str | None = None
    phone: str | None = None
    billing_address: dict[str, Any] | None = None
    tax_id: str | None = None
    created_at: datetime
    updated_at: datetime


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    is_active: bool
    email_verified_at: datetime | None = None
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    customer_profile: CustomerProfileResponse | None = None


class UpdateMeRequest(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=120)
    company_name: str | None = Field(None, max_length=120)
    phone: str | None = Field(None, max_length=40)
    billing_address: dict[str, Any] | None = None
    tax_id: str | None = Field(None, max_length=50)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class UserListResponse(BaseModel):
    items: list[UserResponse]
    next_cursor: str | None = None
