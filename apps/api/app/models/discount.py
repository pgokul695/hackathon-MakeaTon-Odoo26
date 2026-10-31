import enum
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BaseModel

if TYPE_CHECKING:
    from app.models.product import Product


class DiscountType(enum.StrEnum):
    FIXED = "fixed"
    PERCENTAGE = "percentage"


class DiscountAppliesTo(enum.StrEnum):
    PRODUCTS = "products"
    SUBSCRIPTION = "subscription"


class DiscountStatus(enum.StrEnum):
    ACTIVE = "active"
    SCHEDULED = "scheduled"
    EXPIRED = "expired"
    EXHAUSTED = "exhausted"
    ARCHIVED = "archived"


# Secondary table for Discount <-> Product (when applies_to = products)
discount_products = Table(
    "discount_products",
    Base.metadata,
    Column(
        "discount_id",
        UUID(as_uuid=True),
        ForeignKey("discounts.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "product_id",
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)


class Discount(BaseModel):
    __tablename__ = "discounts"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[DiscountType] = mapped_column(
        Enum(DiscountType, name="discount_type_enum", native_enum=False),
        nullable=False,
    )
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    min_purchase_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    min_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    usage_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    times_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    applies_to: Mapped[DiscountAppliesTo] = mapped_column(
        Enum(DiscountAppliesTo, name="discount_applies_to_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint("end_date >= start_date", name="ck_discounts_dates_valid"),
        CheckConstraint("value > 0", name="ck_discounts_value_positive"),
        CheckConstraint(
            "usage_limit IS NULL OR usage_limit >= 1", name="ck_discounts_usage_limit_positive"
        ),
        CheckConstraint("times_used >= 0", name="ck_discounts_times_used_non_negative"),
        CheckConstraint(
            "min_quantity IS NULL OR min_quantity >= 1", name="ck_discounts_min_quantity_positive"
        ),
        CheckConstraint(
            "min_purchase_amount IS NULL OR min_purchase_amount >= 0",
            name="ck_discounts_min_purchase_non_negative",
        ),
    )

    # Relationships
    products: Mapped[list["Product"]] = relationship(
        "Product",
        secondary=discount_products,
    )

    @property
    def derived_state(self) -> DiscountStatus:
        return self.get_derived_state()

    @property
    def product_ids(self) -> list[UUID]:
        return [p.id for p in self.products]

    def get_derived_state(self, on_date: date | None = None) -> DiscountStatus:
        if not self.is_active:
            return DiscountStatus.ARCHIVED
        d = on_date or datetime.now(UTC).date()
        if d < self.start_date:
            return DiscountStatus.SCHEDULED
        if d > self.end_date:
            return DiscountStatus.EXPIRED
        if self.usage_limit is not None and self.times_used >= self.usage_limit:
            return DiscountStatus.EXHAUSTED
        return DiscountStatus.ACTIVE
