import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.pagination import KeysetPage, KeysetParams, paginate_query
from app.models.customer import Customer
from app.models.invoice import Invoice
from app.models.payment import Payment, PaymentReview, PaymentStatus, StripeEvent


class PaymentRepository:
    def get_by_id(self, db: Session, payment_id: uuid.UUID) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.id == payment_id)
            .options(
                joinedload(Payment.invoice),
                joinedload(Payment.customer),
                joinedload(Payment.recorded_by_user),
                joinedload(Payment.voided_by_user),
            )
        )
        return db.execute(stmt).scalar_one_or_none()

    def get_by_id_locked(self, db: Session, payment_id: uuid.UUID) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.id == payment_id)
            .with_for_update()
            .options(
                joinedload(Payment.invoice),
                joinedload(Payment.customer),
            )
        )
        return db.execute(stmt).scalar_one_or_none()

    def get_by_idempotency_key(self, db: Session, key: str) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.idempotency_key == key)
            .options(
                joinedload(Payment.invoice),
                joinedload(Payment.customer),
            )
        )
        return db.execute(stmt).scalar_one_or_none()

    def list_payments(
        self,
        db: Session,
        params: KeysetParams,
        method: str | None = None,
        status: str | None = None,
        customer_id: uuid.UUID | None = None,
        invoice_id: uuid.UUID | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        q: str | None = None,
    ) -> KeysetPage[Payment]:
        stmt = (
            select(Payment)
            .join(Customer, Payment.customer_id == Customer.id)
            .join(Invoice, Payment.invoice_id == Invoice.id)
            .options(
                joinedload(Payment.customer),
                joinedload(Payment.invoice),
                joinedload(Payment.recorded_by_user),
                joinedload(Payment.voided_by_user),
            )
        )

        if method:
            stmt = stmt.where(Payment.method == method)
        if status:
            stmt = stmt.where(Payment.status == status)
        if customer_id:
            stmt = stmt.where(Payment.customer_id == customer_id)
        if invoice_id:
            stmt = stmt.where(Payment.invoice_id == invoice_id)
        if date_from:
            stmt = stmt.where(Payment.payment_date >= date_from)
        if date_to:
            stmt = stmt.where(Payment.payment_date <= date_to)
        if q and q.strip():
            term = f"%{q.strip()}%"
            stmt = stmt.where(
                or_(
                    Invoice.number.ilike(term),
                    Customer.name.ilike(term),
                    Customer.email.ilike(term),
                    Payment.reference.ilike(term),
                )
            )

        return paginate_query(
            session=db,
            query=stmt,
            model=Payment,
            params=params,
            default_sort_field="payment_date",
            default_sort_direction="desc",
        )

    def get_summary(
        self,
        db: Session,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> dict[str, Any]:
        """
        Totals grouped by method and status for a date range in one query.
        """
        # Totals by method (succeeded only for volume)
        m_stmt = (
            select(
                Payment.method,
                func.count(Payment.id).label("count"),
                func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("total_amount"),
            )
            .where(Payment.status == PaymentStatus.SUCCEEDED.value)
            .group_by(Payment.method)
        )
        if date_from:
            m_stmt = m_stmt.where(Payment.payment_date >= date_from)
        if date_to:
            m_stmt = m_stmt.where(Payment.payment_date <= date_to)
        method_rows = db.execute(m_stmt).all()
        by_method = [
            {"method": str(r[0]), "count": int(r[1]), "total_amount": f"{r[2]:.2f}"}
            for r in method_rows
        ]

        # Totals by status
        s_stmt = select(
            Payment.status,
            func.count(Payment.id).label("count"),
            func.coalesce(func.sum(Payment.amount), Decimal("0.00")).label("total_amount"),
        ).group_by(Payment.status)
        if date_from:
            s_stmt = s_stmt.where(Payment.payment_date >= date_from)
        if date_to:
            s_stmt = s_stmt.where(Payment.payment_date <= date_to)
        status_rows = db.execute(s_stmt).all()
        by_status = [
            {"status": str(r[0]), "count": int(r[1]), "total_amount": f"{r[2]:.2f}"}
            for r in status_rows
        ]

        # Total collected (succeeded) vs voided
        collected = sum(
            (Decimal(m["total_amount"]) for m in by_method),
            Decimal("0.00"),
        )
        voided_row = next((s for s in by_status if s["status"] == PaymentStatus.VOIDED.value), None)
        total_voided = voided_row["total_amount"] if voided_row else "0.00"

        return {
            "by_method": by_method,
            "by_status": by_status,
            "total_collected": f"{collected:.2f}",
            "total_voided": total_voided,
        }

    # Stripe Event deduplication
    def get_stripe_event(self, db: Session, event_id: str) -> StripeEvent | None:
        stmt = select(StripeEvent).where(StripeEvent.id == event_id)
        return db.execute(stmt).scalar_one_or_none()

    def create_stripe_event(
        self, db: Session, event_id: str, event_type: str, outcome: str
    ) -> StripeEvent:
        ev = StripeEvent(
            id=event_id,
            event_type=event_type,
            outcome=outcome,
        )
        db.add(ev)
        db.flush()
        return ev

    # Payment Reviews
    def create_payment_review(
        self,
        db: Session,
        reason: str,
        stripe_event_id: str | None = None,
        invoice_id: uuid.UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> PaymentReview:
        review = PaymentReview(
            reason=reason,
            stripe_event_id=stripe_event_id,
            invoice_id=invoice_id,
            details=details,
            status="open",
        )
        db.add(review)
        db.flush()
        return review

    def get_payment_review(self, db: Session, review_id: uuid.UUID) -> PaymentReview | None:
        stmt = (
            select(PaymentReview)
            .where(PaymentReview.id == review_id)
            .options(joinedload(PaymentReview.invoice))
        )
        return db.execute(stmt).scalar_one_or_none()

    def list_payment_reviews(
        self, db: Session, params: KeysetParams, status: str | None = None
    ) -> KeysetPage[PaymentReview]:
        stmt = select(PaymentReview).options(joinedload(PaymentReview.invoice))
        if status:
            stmt = stmt.where(PaymentReview.status == status)

        return paginate_query(
            session=db,
            query=stmt,
            model=PaymentReview,
            params=params,
            default_sort_field="created_at",
            default_sort_direction="desc",
        )


payment_repo = PaymentRepository()
