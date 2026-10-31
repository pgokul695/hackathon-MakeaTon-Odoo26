from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.discount import DiscountAppliesTo, DiscountStatus, DiscountType
from app.schemas.common import MoneyStr


class DiscountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    type: DiscountType
    value: Decimal = Field(..., gt=0)
    min_purchase_amount: Decimal | None = Field(default=None, ge=0)
    min_quantity: int | None = Field(default=None, ge=1)
    start_date: date
    end_date: date
    usage_limit: int | None = Field(default=None, ge=1)
    applies_to: DiscountAppliesTo
    product_ids: list[UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_discount(self) -> "DiscountCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must be greater than or equal to start_date")
        if self.type == DiscountType.PERCENTAGE and self.value > Decimal("100.00"):
            raise ValueError("Percentage discount value cannot exceed 100")
        if self.applies_to == DiscountAppliesTo.PRODUCTS and not self.product_ids:
            raise ValueError("At least one product must be selected for products-scope discount")
        return self


class DiscountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    type: DiscountType | None = None
    value: Decimal | None = Field(default=None, gt=0)
    min_purchase_amount: Decimal | None = Field(default=None, ge=0)
    min_quantity: int | None = Field(default=None, ge=1)
    start_date: date | None = None
    end_date: date | None = None
    usage_limit: int | None = Field(default=None, ge=1)
    applies_to: DiscountAppliesTo | None = None
    is_active: bool | None = None
    product_ids: list[UUID] | None = None

    @model_validator(mode="after")
    def validate_discount_update(self) -> "DiscountUpdate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date must be greater than or equal to start_date")
        if self.type == DiscountType.PERCENTAGE and self.value and self.value > Decimal("100.00"):
            raise ValueError("Percentage discount value cannot exceed 100")
        return self


class DiscountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    type: DiscountType
    value: MoneyStr
    min_purchase_amount: MoneyStr | None = None
    min_quantity: int | None = None
    start_date: date
    end_date: date
    usage_limit: int | None = None
    times_used: int
    applies_to: DiscountAppliesTo
    is_active: bool
    derived_state: DiscountStatus
    product_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class DiscountListResponse(BaseModel):
    items: list[DiscountResponse]
    next_cursor: str | None
    has_more: bool
