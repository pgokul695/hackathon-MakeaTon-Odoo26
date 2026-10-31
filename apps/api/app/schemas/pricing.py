from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import MoneyStr, PercentStr


class PricingPreviewLineInput(BaseModel):
    product_id: UUID
    variant_ids: list[UUID] = Field(default_factory=list)
    quantity: int = Field(default=1, ge=1)
    unit_price_override: Decimal | None = Field(default=None, ge=0)


PricingPreviewLine = PricingPreviewLineInput


class PricingPreviewRequest(BaseModel):
    plan_id: UUID | None = None
    on_date: date | None = None
    lines: list[PricingPreviewLineInput] = Field(default_factory=list)


class TaxBreakdownResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tax_id: str
    name: str
    rate_percent: PercentStr
    price_included: bool
    amount: MoneyStr


TaxBreakdown = TaxBreakdownResponse


class PricedLineItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: str
    product_name: str
    product_type: str
    unit_price: MoneyStr
    quantity: int
    subtotal: MoneyStr
    applied_discount_id: str | None = None
    applied_discount_name: str | None = None
    discount_amount: MoneyStr
    taxable_net: MoneyStr
    taxes: list[TaxBreakdownResponse] = Field(default_factory=list)
    tax_total: MoneyStr
    gross: MoneyStr
    is_plan_fee: bool = False


class PricingPreviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    lines: list[PricedLineItemResponse]
    plan_line: PricedLineItemResponse | None = None
    subtotal: MoneyStr
    discount_total: MoneyStr
    tax_total: MoneyStr
    grand_total: MoneyStr
    redeemable_discount_ids: list[str] = Field(default_factory=list)
