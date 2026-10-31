import enum
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    Enum,
    ForeignKey,
    Numeric,
    String,
    Table,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BaseModel

if TYPE_CHECKING:
    from app.models.product import Product


class TaxScope(enum.StrEnum):
    ALL = "all"
    PRODUCT_TYPES = "product_types"
    SPECIFIC_PRODUCTS = "specific_products"


# Secondary association table for Tax <-> Product (scope=specific_products)
product_taxes = Table(
    "product_taxes",
    Base.metadata,
    Column(
        "tax_id",
        UUID(as_uuid=True),
        ForeignKey("taxes.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "product_id",
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)


class Tax(BaseModel):
    __tablename__ = "taxes"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    rate_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    price_included: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    scope: Mapped[TaxScope] = mapped_column(
        Enum(TaxScope, name="tax_scope_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    product_types: Mapped[list[str] | None] = mapped_column(
        JSONB().with_variant(JSON, "sqlite"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint(
            "rate_percent >= 0 AND rate_percent <= 100",
            name="ck_taxes_rate_percent_range",
        ),
    )

    # Relationships
    specific_products: Mapped[list["Product"]] = relationship(
        "Product",
        secondary=product_taxes,
        back_populates="specific_taxes",
    )

    @property
    def specific_product_ids(self) -> list[UUID]:
        return [p.id for p in self.specific_products]
