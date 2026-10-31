from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.plan import BillingPeriod, PlanAvailability
from app.schemas.common import MoneyStr


class PlanCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    price: Decimal = Field(default=Decimal("0.00"), ge=0)
    billing_period: BillingPeriod = BillingPeriod.MONTHLY
    min_quantity: int = Field(default=1, ge=1)
    available_from: date | None = None
    available_to: date | None = None
    auto_close: bool = False
    closable: bool = True
    pausable: bool = True
    renewable: bool = True

    @model_validator(mode="after")
    def validate_dates(self) -> "PlanCreate":
        if self.available_from and self.available_to and self.available_to < self.available_from:
            raise ValueError("available_to must be greater than or equal to available_from")
        return self


class PlanUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    price: Decimal | None = Field(default=None, ge=0)
    billing_period: BillingPeriod | None = None
    min_quantity: int | None = Field(default=None, ge=1)
    available_from: date | None = None
    available_to: date | None = None
    auto_close: bool | None = None
    closable: bool | None = None
    pausable: bool | None = None
    renewable: bool | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def validate_dates(self) -> "PlanUpdate":
        if self.available_from and self.available_to and self.available_to < self.available_from:
            raise ValueError("available_to must be greater than or equal to available_from")
        return self


class PlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str | None
    price: MoneyStr
    billing_period: BillingPeriod
    min_quantity: int
    available_from: date | None
    available_to: date | None
    auto_close: bool
    closable: bool
    pausable: bool
    renewable: bool
    is_active: bool
    derived_availability: PlanAvailability
    created_at: datetime
    updated_at: datetime


PlanItem = PlanResponse


class PlanListResponse(BaseModel):
    items: list[PlanResponse]
    next_cursor: str | None
    has_more: bool
