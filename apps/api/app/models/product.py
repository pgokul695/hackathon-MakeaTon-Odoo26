import enum
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel

if TYPE_CHECKING:
    from app.models.tax import Tax


class ProductType(enum.StrEnum):
    SOFTWARE = "software"
    ADD_ON = "add_on"
    SERVICE = "service"
    GOODS = "goods"


class Product(BaseModel):
    __tablename__ = "products"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    sku: Mapped[str | None] = mapped_column(String(100), unique=True, index=True, nullable=True)
    type: Mapped[ProductType] = mapped_column(
        Enum(ProductType, name="product_type_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    sales_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    cost_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint("sales_price >= 0", name="ck_products_sales_price_non_negative"),
        CheckConstraint("cost_price >= 0", name="ck_products_cost_price_non_negative"),
    )

    # Relationships
    variants: Mapped[list["ProductVariant"]] = relationship(
        "ProductVariant",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductVariant.attribute, ProductVariant.value",
    )
    specific_taxes: Mapped[list["Tax"]] = relationship(
        "Tax",
        secondary="product_taxes",
        back_populates="specific_products",
    )

    @property
    def margin(self) -> Decimal:
        return self.sales_price - self.cost_price

    @property
    def margin_percent(self) -> Decimal:
        if self.sales_price > Decimal("0.00"):
            pct = (self.margin / self.sales_price) * Decimal("100")
            return pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return Decimal("0.00")

    @property
    def tax_ids(self) -> list[uuid.UUID]:
        return [t.id for t in self.specific_taxes]


class ProductVariant(BaseModel):
    __tablename__ = "product_variants"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    attribute: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(String(100), nullable=False)
    extra_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint(
            "product_id", "attribute", "value", name="uq_product_variants_prod_attr_val"
        ),
    )

    product: Mapped["Product"] = relationship("Product", back_populates="variants")
