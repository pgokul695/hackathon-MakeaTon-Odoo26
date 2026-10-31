import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel

if TYPE_CHECKING:
    from app.models.customer import Customer
    from app.models.payment_term import PaymentTerm
    from app.models.plan import Plan
    from app.models.product import Product, ProductVariant
    from app.models.quotation_template import QuotationTemplate
    from app.models.user import User


class SubscriptionStatus(enum.StrEnum):
    DRAFT = "draft"
    QUOTATION = "quotation"
    CONFIRMED = "confirmed"
    ACTIVE = "active"
    CLOSED = "closed"


class SubscriptionCloseReason(enum.StrEnum):
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    CUSTOMER_REQUEST = "customer_request"
    NON_PAYMENT = "non_payment"
    OTHER = "other"


class SubscriptionEventType(enum.StrEnum):
    CREATED = "created"
    STATUS_CHANGED = "status_changed"
    PAUSED = "paused"
    RESUMED = "resumed"
    LINES_CHANGED = "lines_changed"
    VALIDITY_EXTENDED = "validity_extended"
    RENEWED = "renewed"
    NOTE = "note"


class Subscription(BaseModel):
    __tablename__ = "subscriptions"

    number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("plans.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("quotation_templates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    renewal_of_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("subscriptions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default=SubscriptionStatus.DRAFT.value,
        nullable=False,
        index=True,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_term_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payment_terms.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Pause controls
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Quotation validity
    quotation_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)

    # Lifecycle timestamps
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    close_reason: Mapped[str | None] = mapped_column(String(30), nullable=True)
    close_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Billing hooks
    next_billing_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    last_invoiced_through: Mapped[date | None] = mapped_column(Date, nullable=True)

    # Snapshot totals for one billing period estimate
    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    discount_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    tax_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    grand_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )

    # Relationships
    customer: Mapped["Customer"] = relationship("Customer", back_populates="subscriptions")
    plan: Mapped["Plan"] = relationship("Plan")
    template: Mapped[Optional["QuotationTemplate"]] = relationship("QuotationTemplate")
    payment_term: Mapped["PaymentTerm"] = relationship("PaymentTerm")
    renewal_of: Mapped[Optional["Subscription"]] = relationship(
        "Subscription",
        remote_side="Subscription.id",
        back_populates="renewals",
        foreign_keys=[renewal_of_id],
    )
    renewals: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        back_populates="renewal_of",
        foreign_keys=[renewal_of_id],
    )
    lines: Mapped[list["SubscriptionLine"]] = relationship(
        "SubscriptionLine",
        back_populates="subscription",
        cascade="all, delete-orphan",
        order_by="SubscriptionLine.sort_order",
    )
    events: Mapped[list["SubscriptionEvent"]] = relationship(
        "SubscriptionEvent",
        back_populates="subscription",
        cascade="all, delete-orphan",
        order_by="SubscriptionEvent.created_at.desc()",
    )

    __table_args__ = (
        CheckConstraint("expiry_date > start_date", name="chk_subscriptions_expiry_after_start"),
        CheckConstraint("subtotal >= 0", name="chk_subscriptions_subtotal_non_negative"),
        CheckConstraint(
            "discount_total >= 0", name="chk_subscriptions_discount_total_non_negative"
        ),
        CheckConstraint("tax_total >= 0", name="chk_subscriptions_tax_total_non_negative"),
        CheckConstraint("grand_total >= 0", name="chk_subscriptions_grand_total_non_negative"),
        Index("ix_subscriptions_created_at_id", "created_at", "id"),
    )


class SubscriptionLine(BaseModel):
    __tablename__ = "subscription_lines"

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("subscriptions.id", ondelete="CASCADE"),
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
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    subscription: Mapped["Subscription"] = relationship("Subscription", back_populates="lines")
    product: Mapped["Product"] = relationship("Product")
    selected_variants: Mapped[list["ProductVariant"]] = relationship(
        "ProductVariant",
        secondary="subscription_line_variants",
    )

    __table_args__ = (
        CheckConstraint("quantity >= 1", name="chk_subscription_lines_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="chk_subscription_lines_unit_price_non_negative"),
    )


class SubscriptionLineVariant(BaseModel):
    __tablename__ = "subscription_line_variants"

    line_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("subscription_lines.id", ondelete="CASCADE"),
        primary_key=True,
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("product_variants.id", ondelete="RESTRICT"),
        primary_key=True,
    )


class SubscriptionEvent(BaseModel):
    __tablename__ = "subscription_events"

    subscription_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("subscriptions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON().with_variant(JSONB, "postgresql"),
        default=dict,
        nullable=False,
    )

    # Relationships
    subscription: Mapped["Subscription"] = relationship("Subscription", back_populates="events")
    actor: Mapped[Optional["User"]] = relationship("User")
