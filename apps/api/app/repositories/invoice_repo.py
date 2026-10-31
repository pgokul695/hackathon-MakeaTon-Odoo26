import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.pagination import KeysetPage, KeysetParams, paginate_query
from app.models.customer import Customer
from app.models.invoice import (
    Invoice,
    InvoiceCounter,
    InvoiceEvent,
    InvoiceLine,
    InvoiceStatus,
)
from app.models.payment import PaymentLink
from app.models.subscription import Subscription


class InvoiceRepository:
    def get_by_id(self, db: Session, invoice_id: uuid.UUID) -> Invoice | None:
        stmt = (
            select(Invoice)
            .where(Invoice.id == invoice_id)
            .options(
                joinedload(Invoice.customer),
                joinedload(Invoice.subscription),
                selectinload(Invoice.lines).selectinload(InvoiceLine.taxes),
                selectinload(Invoice.events),
                selectinload(Invoice.payments),
                selectinload(Invoice.payment_links),
            )
        )
        return db.execute(stmt).scalar_one_or_none()

    def get_by_id_locked(self, db: Session, invoice_id: uuid.UUID) -> Invoice | None:
        stmt = (
            select(Invoice)
            .where(Invoice.id == invoice_id)
            .with_for_update()
            .options(
                joinedload(Invoice.customer),
                joinedload(Invoice.subscription),
                selectinload(Invoice.lines).selectinload(InvoiceLine.taxes),
                selectinload(Invoice.events),
                selectinload(Invoice.payments),
                selectinload(Invoice.payment_links),
            )
        )
        return db.execute(stmt).scalar_one_or_none()

    def get_by_number(self, db: Session, number: str) -> Invoice | None:
        stmt = (
            select(Invoice)
            .where(Invoice.number == number)
            .options(
                joinedload(Invoice.customer),
                joinedload(Invoice.subscription),
                selectinload(Invoice.lines).selectinload(InvoiceLine.taxes),
                selectinload(Invoice.events),
            )
        )
        return db.execute(stmt).scalar_one_or_none()

    def get_next_number(self, db: Session, year: int) -> str:
        """
        Generates gap-free sequential invoice number: INV-{YYYY}-{NNNNNN}.
        Uses invoice_counters with row-level lock.
        """
        stmt = select(InvoiceCounter).where(InvoiceCounter.year == year).with_for_update()
        counter = db.execute(stmt).scalar_one_or_none()
        if not counter:
            counter = InvoiceCounter(year=year, last_value=1)
            db.add(counter)
            db.flush()
            val = 1
        else:
            counter.last_value += 1
            val = counter.last_value
            db.flush()
        return f"INV-{year}-{val:06d}"

    def list_invoices(
        self,
        db: Session,
        params: KeysetParams,
        customer_id: uuid.UUID | None = None,
        subscription_id: uuid.UUID | None = None,
        status: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        q: str | None = None,
    ) -> KeysetPage[Invoice]:
        stmt = (
            select(Invoice)
            .join(Customer, Invoice.customer_id == Customer.id)
            .outerjoin(Subscription, Invoice.subscription_id == Subscription.id)
            .options(
                joinedload(Invoice.customer),
                joinedload(Invoice.subscription),
            )
        )

        if customer_id:
            stmt = stmt.where(Invoice.customer_id == customer_id)
        if subscription_id:
            stmt = stmt.where(Invoice.subscription_id == subscription_id)
        if status:
            stmt = stmt.where(Invoice.status == status)
        if date_from:
            stmt = stmt.where(Invoice.issue_date >= date_from)
        if date_to:
            stmt = stmt.where(Invoice.issue_date <= date_to)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    Invoice.number.ilike(term),
                    Customer.name.ilike(term),
                    Customer.email.ilike(term),
                    Customer.company_name.ilike(term),
                )
            )

        return paginate_query(
            session=db,
            query=stmt,
            model=Invoice,
            params=params,
            default_sort_field="issue_date",
            default_sort_direction="desc",
        )

    def get_summary(
        self,
        db: Session,
        customer_id: uuid.UUID | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> dict[str, dict[str, Any]]:
        """
        Grouped aggregate totals by status and overdue bucket.
        """
        stmt = select(
            Invoice.status,
            func.count(Invoice.id).label("count"),
            func.coalesce(func.sum(Invoice.grand_total), Decimal("0.00")).label("total_amount"),
            func.coalesce(func.sum(Invoice.amount_due), Decimal("0.00")).label("total_due"),
        ).group_by(Invoice.status)

        if customer_id:
            stmt = stmt.where(Invoice.customer_id == customer_id)
        if date_from:
            stmt = stmt.where(Invoice.issue_date >= date_from)
        if date_to:
            stmt = stmt.where(Invoice.issue_date <= date_to)

        rows = db.execute(stmt).all()
        summary = {
            InvoiceStatus.DRAFT.value: {"count": 0, "total_amount": "0.00", "total_due": "0.00"},
            InvoiceStatus.CONFIRMED.value: {
                "count": 0,
                "total_amount": "0.00",
                "total_due": "0.00",
            },
            InvoiceStatus.PAID.value: {"count": 0, "total_amount": "0.00", "total_due": "0.00"},
            InvoiceStatus.CANCELLED.value: {
                "count": 0,
                "total_amount": "0.00",
                "total_due": "0.00",
            },
        }
        for r in rows:
            st = str(r[0])
            if st in summary:
                summary[st] = {
                    "count": int(r[1]),
                    "total_amount": f"{r[2]:.2f}",
                    "total_due": f"{r[3]:.2f}",
                }

        # Calculate overdue totals (confirmed with due_date < current_date and amount_due > 0)
        today = date.today()
        overdue_stmt = select(
            func.count(Invoice.id).label("count"),
            func.coalesce(func.sum(Invoice.amount_due), Decimal("0.00")).label("total_due"),
        ).where(
            Invoice.status == InvoiceStatus.CONFIRMED.value,
            Invoice.due_date < today,
            Invoice.amount_due > 0,
        )
        if customer_id:
            overdue_stmt = overdue_stmt.where(Invoice.customer_id == customer_id)
        if date_from:
            overdue_stmt = overdue_stmt.where(Invoice.issue_date >= date_from)
        if date_to:
            overdue_stmt = overdue_stmt.where(Invoice.issue_date <= date_to)

        overdue_row = db.execute(overdue_stmt).one()
        summary["overdue"] = {
            "count": int(overdue_row[0]),
            "total_amount": f"{overdue_row[1]:.2f}",
            "total_due": f"{overdue_row[1]:.2f}",
        }

        return summary

    def add_event(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        event_type: str,
        actor_id: uuid.UUID | None = None,
        actor_type: str = "staff",
        from_status: str | None = None,
        to_status: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> InvoiceEvent:
        ev = InvoiceEvent(
            invoice_id=invoice_id,
            event_type=event_type,
            from_status=from_status,
            to_status=to_status,
            actor_id=actor_id,
            actor_type=actor_type,
            details=details,
        )
        db.add(ev)
        db.flush()
        return ev

    def get_active_payment_link(self, db: Session, invoice_id: uuid.UUID) -> PaymentLink | None:
        stmt = (
            select(PaymentLink)
            .where(PaymentLink.invoice_id == invoice_id, PaymentLink.active.is_(True))
            .order_by(PaymentLink.created_at.desc())
        )
        return db.execute(stmt).scalars().first()

    def deactivate_active_links(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        reason: str,
        deactivated_at: datetime | None = None,
    ) -> None:
        stmt = select(PaymentLink).where(
            PaymentLink.invoice_id == invoice_id, PaymentLink.active.is_(True)
        )
        links = db.execute(stmt).scalars().all()
        now = deactivated_at or datetime.now()
        for link in links:
            link.active = False
            link.deactivated_at = now
            link.deactivation_reason = reason
        db.flush()


invoice_repo = InvoiceRepository()
