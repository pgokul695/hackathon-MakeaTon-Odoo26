from datetime import date, datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InvoiceLineTaxResponse(BaseModel):
    id: UUID
    name: str
    rate: str
    amount: str

    model_config = ConfigDict(from_attributes=True)


class InvoiceLineResponse(BaseModel):
    id: UUID
    product_id: UUID | None = None
    product_variant_id: UUID | None = None
    description: str
    quantity: str
    unit_price: str
    subtotal: str
    discount_amount: str
    tax_amount: str
    total_amount: str
    position: int
    taxes: list[InvoiceLineTaxResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class InvoiceEventResponse(BaseModel):
    id: UUID
    event_type: str
    from_status: str | None = None
    to_status: str | None = None
    actor_id: UUID | None = None
    actor_type: str
    details: dict[str, Any] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvoiceResponse(BaseModel):
    id: UUID
    number: str | None = None
    subscription_id: UUID | None = None
    customer_id: UUID
    customer_name: str | None = None
    customer_email: str | None = None
    customer_tax_id: str | None = None
    customer_billing_address: dict[str, Any] | None = None
    status: str
    issue_date: date
    due_date: date
    period_start: date | None = None
    period_end: date | None = None
    subtotal: str
    discount_total: str
    tax_total: str
    grand_total: str
    amount_paid: str
    amount_due: str
    currency: str
    paid_at: datetime | None = None
    cancelled_at: datetime | None = None
    cancellation_reason: str | None = None
    payment_link_url: str | None = None
    notes: str | None = None
    lines: list[InvoiceLineResponse] = Field(default_factory=list)
    events: list[InvoiceEventResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvoiceSummaryItem(BaseModel):
    id: UUID
    number: str | None = None
    customer_id: UUID
    customer_name: str | None = None
    customer_email: str | None = None
    subscription_id: UUID | None = None
    subscription_number: str | None = None
    status: str
    issue_date: date
    due_date: date
    period_start: date | None = None
    period_end: date | None = None
    grand_total: str
    amount_paid: str
    amount_due: str
    currency: str
    payment_link_url: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvoiceListResponse(BaseModel):
    items: list[InvoiceSummaryItem]
    next_cursor: str | None = None
    has_more: bool = False


class InvoiceTotalsByStatus(BaseModel):
    count: int = 0
    total_amount: str = "0.00"
    total_due: str = "0.00"


class InvoiceSummaryResponse(BaseModel):
    draft: InvoiceTotalsByStatus = Field(default_factory=InvoiceTotalsByStatus)
    confirmed: InvoiceTotalsByStatus = Field(default_factory=InvoiceTotalsByStatus)
    paid: InvoiceTotalsByStatus = Field(default_factory=InvoiceTotalsByStatus)
    cancelled: InvoiceTotalsByStatus = Field(default_factory=InvoiceTotalsByStatus)
    overdue: InvoiceTotalsByStatus = Field(default_factory=InvoiceTotalsByStatus)


class InvoiceCancelRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)


class BulkConfirmRequest(BaseModel):
    invoice_ids: list[UUID] = Field(..., min_length=1)


class BulkConfirmResponse(BaseModel):
    confirmed_count: int
    errors: list[dict[str, Any]] = Field(default_factory=list)
