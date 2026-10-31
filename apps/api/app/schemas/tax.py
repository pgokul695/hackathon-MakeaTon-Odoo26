from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.tax import TaxScope
from app.schemas.common import PercentStr


class TaxCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    rate_percent: Decimal = Field(..., ge=0, le=100)
    price_included: bool = False
    scope: TaxScope = TaxScope.ALL
    product_types: list[str] | None = None
    specific_product_ids: list[UUID] = Field(default_factory=list)


class TaxUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    rate_percent: Decimal | None = Field(default=None, ge=0, le=100)
    price_included: bool | None = None
    scope: TaxScope | None = None
    product_types: list[str] | None = None
    specific_product_ids: list[UUID] | None = None
    is_active: bool | None = None


class TaxResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    rate_percent: PercentStr
    price_included: bool
    scope: TaxScope
    product_types: list[str] | None
    specific_product_ids: list[UUID] = Field(default_factory=list)
    is_active: bool
    created_at: datetime
    updated_at: datetime


class TaxListResponse(BaseModel):
    items: list[TaxResponse]
    next_cursor: str | None
    has_more: bool
