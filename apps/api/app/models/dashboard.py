import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel

if TYPE_CHECKING:
    from app.models.email import EmailOutbox
    from app.models.invoice import Invoice
    from app.models.subscription import Subscription


class DailyMetrics(BaseModel):
    __tablename__ = "daily_metrics"

    date: Mapped[date] = mapped_column(Date, primary_key=True)
    active_subscriptions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    mrr: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    billed: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    collected: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    outstanding: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    overdue_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    overdue_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class ReminderLog(BaseModel):
    __tablename__ = "reminder_log"

    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("invoices.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("subscriptions.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    kind: Mapped[str] = mapped_column(String(50), nullable=False)
    offset_days: Mapped[int] = mapped_column(Integer, nullable=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    outbox_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("email_outbox.id", ondelete="SET NULL"),
        nullable=True,
    )

    invoice: Mapped["Invoice | None"] = relationship("Invoice")
    subscription: Mapped["Subscription | None"] = relationship("Subscription")
    outbox: Mapped["EmailOutbox | None"] = relationship("EmailOutbox")

    __table_args__ = (
        Index(
            "uq_reminder_invoice",
            invoice_id,
            kind,
            offset_days,
            unique=True,
            postgresql_where=(invoice_id.isnot(None)),
        ),
        Index(
            "uq_reminder_subscription",
            subscription_id,
            kind,
            offset_days,
            unique=True,
            postgresql_where=(subscription_id.isnot(None)),
        ),
    )
