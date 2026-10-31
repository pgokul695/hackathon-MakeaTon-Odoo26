import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BaseModel

if TYPE_CHECKING:
    from app.models.plan import Plan
    from app.models.product import Product, ProductVariant


# Secondary table for Template Line <-> ProductVariant
template_line_variants = Table(
    "template_line_variants",
    Base.metadata,
    Column(
        "line_id",
        UUID(as_uuid=True),
        ForeignKey("quotation_template_lines.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "variant_id",
        UUID(as_uuid=True),
        ForeignKey("product_variants.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)


class QuotationTemplate(BaseModel):
    __tablename__ = "quotation_templates"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    validity_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    __table_args__ = (
        CheckConstraint("validity_days >= 1", name="ck_quotation_templates_validity_days_positive"),
    )

    # Relationships
    plan: Mapped["Plan"] = relationship("Plan", back_populates="quotation_templates")
    lines: Mapped[list["QuotationTemplateLine"]] = relationship(
        "QuotationTemplateLine",
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="QuotationTemplateLine.sort_order, QuotationTemplateLine.created_at",
    )


class QuotationTemplateLine(BaseModel):
    __tablename__ = "quotation_template_lines"

    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("quotation_templates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    unit_price_override: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        CheckConstraint("quantity >= 1", name="ck_template_lines_quantity_positive"),
        CheckConstraint(
            "unit_price_override IS NULL OR unit_price_override >= 0",
            name="ck_template_lines_price_override_non_negative",
        ),
    )

    # Relationships
    template: Mapped["QuotationTemplate"] = relationship(
        "QuotationTemplate", back_populates="lines"
    )
    product: Mapped["Product"] = relationship("Product")
    selected_variants: Mapped[list["ProductVariant"]] = relationship(
        "ProductVariant",
        secondary=template_line_variants,
    )

    @property
    def product_name(self) -> str:
        return self.product.name if self.product else ""

    @property
    def selected_variant_ids(self) -> list[uuid.UUID]:
        return [v.id for v in self.selected_variants]
