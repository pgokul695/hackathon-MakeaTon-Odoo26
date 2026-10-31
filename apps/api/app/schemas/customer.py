import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CustomerCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    company_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    billing_address: dict[str, Any] | None = None
    tax_id: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class CustomerUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    company_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    billing_address: dict[str, Any] | None = None
    tax_id: str | None = Field(default=None, max_length=100)
    notes: str | None = None


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    company_name: str | None
    email: str
    phone: str | None
    billing_address: dict[str, Any] | None
    tax_id: str | None
    notes: str | None
    user_id: uuid.UUID | None
    is_active: bool
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
    has_portal_login: bool = False


class CustomerSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    email: str
    company_name: str | None = None


class CustomerPortalInviteResponse(BaseModel):
    invitation_id: str
    id: str | None = None
    email: str
    role: str = "customer"
    status: str = "pending"
    expires_at: str
