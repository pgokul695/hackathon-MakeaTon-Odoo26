from datetime import date
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.payment import PaymentResponse


class PortalSummaryResponse(BaseModel):
    active_subscriptions_count: int = 0
    outstanding_amount: str = "0.00"
    overdue_count: int = 0
    next_invoice_date: date | None = None
    next_invoice_estimate: str | None = None
    recent_payments: list[PaymentResponse] = Field(default_factory=list)


class CustomerProfileUpdateRequest(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    phone: str | None = Field(None, max_length=50)
    company_name: str | None = Field(None, max_length=255)
    tax_id: str | None = Field(None, max_length=50)
    billing_address: dict[str, Any] | None = None


class CustomerProfileResponse(BaseModel):
    id: UUID
    name: str
    email: str
    phone: str | None = None
    company_name: str | None = None
    tax_id: str | None = None
    billing_address: dict[str, Any] | None = None

    model_config = ConfigDict(from_attributes=True)


class SubscriptionActionReasonRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)
    note: str | None = Field(None, max_length=500)
