from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.payment import PaymentMethod


class PaymentCreateRequest(BaseModel):
    method: PaymentMethod
    amount: Decimal = Field(..., gt=0)
    payment_date: date
    reference: str | None = Field(None, max_length=255)
    note: str | None = None
    idempotency_key: str | None = Field(None, max_length=255)


class PaymentVoidRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)


class PaymentResponse(BaseModel):
    id: UUID
    invoice_id: UUID
    invoice_number: str | None = None
    customer_id: UUID
    customer_name: str | None = None
    method: str
    amount: str
    payment_date: date
    reference: str | None = None
    note: str | None = None
    status: str
    recorded_by: UUID | None = None
    recorded_by_name: str | None = None
    idempotency_key: str | None = None
    stripe_checkout_session_id: str | None = None
    stripe_payment_intent_id: str | None = None
    stripe_charge_id: str | None = None
    voided_at: datetime | None = None
    voided_by: UUID | None = None
    void_reason: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaymentListResponse(BaseModel):
    items: list[PaymentResponse]
    next_cursor: str | None = None
    has_more: bool = False


class PaymentMethodSummary(BaseModel):
    method: str
    count: int = 0
    total_amount: str = "0.00"


class PaymentStatusSummary(BaseModel):
    status: str
    count: int = 0
    total_amount: str = "0.00"


class PaymentSummaryResponse(BaseModel):
    by_method: list[PaymentMethodSummary] = Field(default_factory=list)
    by_status: list[PaymentStatusSummary] = Field(default_factory=list)
    total_collected: str = "0.00"
    total_voided: str = "0.00"


class PaymentLinkResponse(BaseModel):
    id: UUID
    invoice_id: UUID
    invoice_number: str | None = None
    url: str
    amount: str
    currency: str
    active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PaymentReviewResponse(BaseModel):
    id: UUID
    stripe_event_id: str | None = None
    invoice_id: UUID | None = None
    invoice_number: str | None = None
    reason: str
    details: dict[str, Any] | None = None
    status: str
    resolved_by: UUID | None = None
    resolution_note: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class PaymentReviewResolveRequest(BaseModel):
    resolution_note: str = Field(..., min_length=1, max_length=500)


class PaymentReviewListResponse(BaseModel):
    items: list[PaymentReviewResponse]
    next_cursor: str | None = None
    has_more: bool = False
