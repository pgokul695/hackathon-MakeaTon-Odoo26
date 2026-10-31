from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import MoneyStr


class TemplateLineCreate(BaseModel):
    product_id: UUID
    quantity: int = Field(default=1, ge=1)
    unit_price_override: Decimal | None = Field(default=None, ge=0)
    variant_ids: list[UUID] = Field(default_factory=list)
    sort_order: int = 0


class TemplateLineUpdate(BaseModel):
    quantity: int | None = Field(default=None, ge=1)
    unit_price_override: Decimal | None = Field(default=None, ge=0)
    variant_ids: list[UUID] | None = None
    sort_order: int | None = None


class TemplateLineResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    template_id: UUID
    product_id: UUID
    product_name: str
    quantity: int
    unit_price_override: MoneyStr | None = None
    sort_order: int
    selected_variant_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class QuotationTemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    validity_days: int = Field(default=30, ge=1)
    plan_id: UUID
    lines: list[TemplateLineCreate] = Field(default_factory=list)


class QuotationTemplateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    validity_days: int | None = Field(default=None, ge=1)
    plan_id: UUID | None = None
    is_active: bool | None = None


class QuotationTemplateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    validity_days: int
    plan_id: UUID
    is_active: bool
    lines: list[TemplateLineResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class QuotationTemplateListResponse(BaseModel):
    items: list[QuotationTemplateResponse]
    next_cursor: str | None
    has_more: bool


class TemplateLineReorderItem(BaseModel):
    id: UUID
    sort_order: int


class TemplateLineReorderRequest(BaseModel):
    lines: list[TemplateLineReorderItem]
