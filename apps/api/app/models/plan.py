import enum
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Date, Enum, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel

if TYPE_CHECKING:
    from app.models.quotation_template import QuotationTemplate


class BillingPeriod(enum.StrEnum):
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class PlanAvailability(enum.StrEnum):
    AVAILABLE = "available"
    SCHEDULED = "scheduled"
    EXPIRED = "expired"
    ARCHIVED = "archived"


class Plan(BaseModel):
    __tablename__ = "plans"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0.00"))
    billing_period: Mapped[BillingPeriod] = mapped_column(
        Enum(BillingPeriod, name="billing_period_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    min_quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    available_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    available_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    auto_close: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    closable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    pausable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    renewable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_plans_price_non_negative"),
        CheckConstraint("min_quantity >= 1", name="ck_plans_min_quantity_positive"),
        CheckConstraint(
            "available_from IS NULL OR available_to IS NULL OR available_to >= available_from",
            name="ck_plans_dates_valid",
        ),
    )

    # Relationships
    quotation_templates: Mapped[list["QuotationTemplate"]] = relationship(
        "QuotationTemplate",
        back_populates="plan",
    )

    @property
    def derived_availability(self) -> PlanAvailability:
        return self.get_derived_availability()

    def get_derived_availability(self, on_date: date | None = None) -> PlanAvailability:
        if not self.is_active:
            return PlanAvailability.ARCHIVED
        d = on_date or datetime.now(UTC).date()
        if self.available_from and d < self.available_from:
            return PlanAvailability.SCHEDULED
        if self.available_to and d > self.available_to:
            return PlanAvailability.EXPIRED
        return PlanAvailability.AVAILABLE
