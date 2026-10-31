import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import MoneyStr
from app.schemas.customer import CustomerSummary
from app.schemas.payment_term import PaymentTermResponse
from app.schemas.plan import PlanItem
from app.schemas.pricing import PricingPreviewResponse, TaxBreakdown
from app.schemas.product import ProductVariantItem


class SubscriptionLineCreateRequest(BaseModel):
    product_id: uuid.UUID
    variant_ids: list[uuid.UUID] = Field(default_factory=list)
    quantity: int = Field(default=1, ge=1)
    unit_price_override: Decimal | None = Field(default=None, ge=0)


class SubscriptionCreateRequest(BaseModel):
    customer_id: uuid.UUID
    start_date: date
    expiry_date: date
    payment_term_id: uuid.UUID
    plan_id: uuid.UUID | None = None
    template_id: uuid.UUID | None = None
    notes: str | None = None
    lines: list[SubscriptionLineCreateRequest] = Field(default_factory=list)


class SubscriptionUpdateRequest(BaseModel):
    start_date: date | None = None
    expiry_date: date | None = None
    payment_term_id: uuid.UUID | None = None
    notes: str | None = None


class SubscriptionChangeLinesRequest(BaseModel):
    lines: list[SubscriptionLineCreateRequest] = Field(..., min_length=1)
    reason: str = Field(..., min_length=1, max_length=500)


class SubscriptionActionReasonRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)
    close_note: str | None = None


class SubscriptionExtendValidityRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    new_valid_until: date | None = None
    valid_until: date | None = None

    @property
    def target_valid_until(self) -> date:
        val = self.new_valid_until or self.valid_until
        if val is None:
            raise ValueError("new_valid_until or valid_until is required")
        return val


class SubscriptionSendQuotationRequest(BaseModel):
    send_email: bool = False


class SubscriptionCountsResponse(BaseModel):
    draft: int = 0
    quotation: int = 0
    confirmed: int = 0
    active: int = 0
    closed: int = 0


class ActionCapabilityResponse(BaseModel):
    action: str
    allowed: bool
    disabled_reason: str | None = None


class SubscriptionLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    product_type: str
    quantity: int
    unit_price: MoneyStr
    subtotal: MoneyStr
    applied_discount_amount: MoneyStr = Decimal("0.00")
    taxable_net: MoneyStr
    tax_amount: MoneyStr
    gross_amount: MoneyStr
    taxes: list[TaxBreakdown] = Field(default_factory=list)
    selected_variants: list[ProductVariantItem] = Field(default_factory=list)
    sort_order: int


class SubscriptionEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: str
    from_status: str | None
    to_status: str | None
    actor_user_id: uuid.UUID | None
    actor_name: str | None = None
    reason: str | None
    metadata: dict[str, Any] = Field(default_factory=dict, alias="metadata_")
    created_at: datetime


class SubscriptionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    number: str
    customer_id: uuid.UUID
    customer_name: str
    customer_company: str | None = None
    plan_id: uuid.UUID
    plan_name: str
    billing_period: str
    status: str
    is_paused: bool
    start_date: str
    expiry_date: str
    next_billing_date: str | None = None
    subtotal: MoneyStr
    discount_total: MoneyStr
    tax_total: MoneyStr
    grand_total: MoneyStr
    created_at: datetime
    quotation_expired: bool = False
    past_expiry: bool = False


class SubscriptionDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    number: str
    status: str
    is_paused: bool
    paused_at: datetime | None
    start_date: str
    expiry_date: str
    next_billing_date: str | None
    quotation_date: str | None
    valid_until: str | None
    confirmed_at: datetime | None
    activated_at: datetime | None
    closed_at: datetime | None
    close_reason: str | None
    close_note: str | None
    notes: str | None
    template_id: uuid.UUID | None
    renewal_of_id: uuid.UUID | None
    subtotal: MoneyStr
    discount_total: MoneyStr
    tax_total: MoneyStr
    grand_total: MoneyStr
    created_at: datetime
    updated_at: datetime

    quotation_expired: bool = False
    past_expiry: bool = False

    customer: CustomerSummary
    plan: PlanItem
    payment_term: PaymentTermResponse
    plan_capabilities: dict[str, bool] = Field(default_factory=dict)

    lines: list[SubscriptionLineResponse] = Field(default_factory=list)
    events: list[SubscriptionEventResponse] = Field(default_factory=list)
    allowed_actions: list[ActionCapabilityResponse] = Field(default_factory=list)
    pricing_breakdown: PricingPreviewResponse | None = None
