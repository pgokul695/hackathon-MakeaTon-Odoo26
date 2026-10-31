from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.product import ProductType
from app.schemas.common import MoneyStr, PercentStr


class ProductVariantBase(BaseModel):
    attribute: str = Field(..., min_length=1, max_length=100)
    value: str = Field(..., min_length=1, max_length=100)
    extra_price: Decimal = Field(default=Decimal("0.00"))


class ProductVariantCreate(ProductVariantBase):
    pass


class ProductVariantUpdate(BaseModel):
    attribute: str | None = Field(default=None, min_length=1, max_length=100)
    value: str | None = Field(default=None, min_length=1, max_length=100)
    extra_price: Decimal | None = None
    is_active: bool | None = None


class ProductVariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    attribute: str
    value: str
    extra_price: MoneyStr
    is_active: bool
    created_at: datetime
    updated_at: datetime


ProductVariantItem = ProductVariantResponse


class BulkVariantItem(BaseModel):
    id: UUID | None = None
    attribute: str = Field(..., min_length=1, max_length=100)
    value: str = Field(..., min_length=1, max_length=100)
    extra_price: Decimal = Field(default=Decimal("0.00"))
    is_active: bool = True


class BulkVariantsRequest(BaseModel):
    variants: list[BulkVariantItem]


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    sku: str | None = Field(default=None, max_length=100)
    type: ProductType = ProductType.SOFTWARE
    sales_price: Decimal = Field(default=Decimal("0.00"), ge=0)
    cost_price: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: str | None = None
    tax_ids: list[UUID] = Field(default_factory=list)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    sku: str | None = Field(default=None, max_length=100)
    type: ProductType | None = None
    sales_price: Decimal | None = Field(default=None, ge=0)
    cost_price: Decimal | None = Field(default=None, ge=0)
    notes: str | None = None
    is_active: bool | None = None
    tax_ids: list[UUID] | None = None


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    sku: str | None
    type: ProductType
    sales_price: MoneyStr
    cost_price: MoneyStr
    margin: MoneyStr
    margin_percent: PercentStr
    notes: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    variants: list[ProductVariantResponse] = Field(default_factory=list)
    tax_ids: list[UUID] = Field(default_factory=list)


class ProductListResponse(BaseModel):
    items: list[ProductResponse]
    next_cursor: str | None
    has_more: bool
