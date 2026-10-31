import threading
import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.clock import Clock, system_clock
from app.core.config import settings
from app.core.pagination import KeysetParams, KeysetResponse, paginate_query
from app.models.customer import Customer
from app.models.subscription import (
    Subscription,
    SubscriptionEvent,
    SubscriptionEventType,
    SubscriptionLine,
    SubscriptionLineVariant,
    SubscriptionStatus,
)

_sqlite_seq_lock = threading.Lock()
_sqlite_seq_counter = 0


class SubscriptionRepository:
    def generate_number(self, session: Session) -> str:
        """
        Generates a unique, non-colliding subscription number (e.g. SUB-000123).
        Uses a PostgreSQL sequence in production/dev, and a synchronized counter for SQLite tests.
        """
        prefix = settings.SUBSCRIPTION_NUMBER_PREFIX
        bind = session.get_bind()
        dialect_name = bind.dialect.name if bind else "postgresql"

        if dialect_name == "postgresql":
            val = session.execute(text("SELECT nextval('subscription_number_seq')")).scalar_one()
            return f"{prefix}{int(val):06d}"
        else:
            global _sqlite_seq_counter
            with _sqlite_seq_lock:
                if _sqlite_seq_counter == 0:
                    max_val = (
                        session.execute(text("SELECT count(*) FROM subscriptions")).scalar() or 0
                    )
                    _sqlite_seq_counter = max_val + 1
                else:
                    _sqlite_seq_counter += 1
                return f"{prefix}{_sqlite_seq_counter:06d}"

    def get_by_id(
        self, session: Session, subscription_id: uuid.UUID, for_update: bool = False
    ) -> Subscription | None:
        stmt = (
            select(Subscription)
            .options(
                joinedload(Subscription.customer),
                joinedload(Subscription.plan),
                joinedload(Subscription.payment_term),
                joinedload(Subscription.template),
                joinedload(Subscription.renewal_of),
                selectinload(Subscription.lines).joinedload(SubscriptionLine.product),
                selectinload(Subscription.lines).selectinload(SubscriptionLine.selected_variants),
                selectinload(Subscription.events).joinedload(SubscriptionEvent.actor),
            )
            .where(Subscription.id == subscription_id)
        )
        if for_update:
            stmt = stmt.with_for_update()

        return session.execute(stmt).unique().scalar_one_or_none()

    def get_by_number(self, session: Session, number: str) -> Subscription | None:
        return (
            session.execute(select(Subscription).where(Subscription.number == number.strip()))
            .scalars()
            .first()
        )

    def count_open_renewals(self, session: Session, subscription_id: uuid.UUID) -> int:
        return (
            session.execute(
                select(func.count(Subscription.id)).where(
                    Subscription.renewal_of_id == subscription_id,
                    Subscription.status != SubscriptionStatus.CLOSED.value,
                )
            ).scalar()
            or 0
        )

    def get_status_counts(
        self, session: Session, customer_id: uuid.UUID | None = None
    ) -> dict[str, int]:
        """One cheap grouped query for status count badges."""
        stmt = select(Subscription.status, func.count(Subscription.id))
        if customer_id:
            stmt = stmt.where(Subscription.customer_id == customer_id)
        stmt = stmt.group_by(Subscription.status)

        rows = session.execute(stmt).all()
        counts = {status.value: 0 for status in SubscriptionStatus}
        for st, count in rows:
            if st in counts:
                counts[st] = count
        return counts

    def list_subscriptions(
        self,
        session: Session,
        params: KeysetParams,
        customer_id: uuid.UUID | None = None,
        plan_id: uuid.UUID | None = None,
        status: str | None = None,
        is_paused: bool | None = None,
        expiring_within_days: int | None = None,
        past_expiry: bool | None = None,
        quotation_expired: bool | None = None,
        created_from: date | None = None,
        created_to: date | None = None,
        start_from: date | None = None,
        start_to: date | None = None,
        expiry_from: date | None = None,
        expiry_to: date | None = None,
        q: str | None = None,
        clock: Clock | None = None,
    ) -> KeysetResponse[Subscription]:
        clk = clock or system_clock
        today = clk.today()

        query = (
            select(Subscription)
            .join(Customer, Subscription.customer_id == Customer.id)
            .options(
                joinedload(Subscription.customer),
                joinedload(Subscription.plan),
                joinedload(Subscription.payment_term),
            )
        )

        if customer_id:
            query = query.where(Subscription.customer_id == customer_id)
        if plan_id:
            query = query.where(Subscription.plan_id == plan_id)
        if status:
            query = query.where(Subscription.status == status)
        if is_paused is not None:
            query = query.where(Subscription.is_paused == is_paused)

        if quotation_expired is True:
            query = query.where(
                Subscription.status == SubscriptionStatus.QUOTATION.value,
                Subscription.valid_until < today,
            )
        elif quotation_expired is False:
            query = query.where(
                Subscription.status == SubscriptionStatus.QUOTATION.value,
                Subscription.valid_until >= today,
            )

        if past_expiry is True:
            query = query.where(
                Subscription.status == SubscriptionStatus.ACTIVE.value,
                Subscription.expiry_date < today,
            )
        elif past_expiry is False:
            query = query.where(
                Subscription.status == SubscriptionStatus.ACTIVE.value,
                Subscription.expiry_date >= today,
            )

        if expiring_within_days is not None and expiring_within_days > 0:
            from datetime import timedelta

            threshold = clk.today()
            max_date = threshold + timedelta(days=expiring_within_days)
            query = query.where(
                Subscription.status == SubscriptionStatus.ACTIVE.value,
                Subscription.expiry_date >= threshold,
                Subscription.expiry_date <= max_date,
            )

        if created_from:
            query = query.where(Subscription.created_at >= created_from)
        if created_to:
            query = query.where(Subscription.created_at <= created_to)

        if start_from:
            query = query.where(Subscription.start_date >= start_from)
        if start_to:
            query = query.where(Subscription.start_date <= start_to)
        if expiry_from:
            query = query.where(Subscription.expiry_date >= expiry_from)
        if expiry_to:
            query = query.where(Subscription.expiry_date <= expiry_to)

        if q and q.strip():
            term = f"%{q.strip()}%"
            query = query.where(
                or_(
                    Subscription.number.ilike(term),
                    Customer.name.ilike(term),
                    Customer.company_name.ilike(term),
                    Customer.email.ilike(term),
                )
            )

        return paginate_query(
            session=session,
            query=query,
            model=Subscription,
            params=params,
            default_sort_field="created_at",
            default_sort_direction="desc",
        )

    def create(
        self,
        session: Session,
        number: str,
        customer_id: uuid.UUID,
        plan_id: uuid.UUID,
        start_date: date,
        expiry_date: date,
        payment_term_id: uuid.UUID,
        template_id: uuid.UUID | None = None,
        renewal_of_id: uuid.UUID | None = None,
        notes: str | None = None,
        subtotal: Decimal = Decimal("0.00"),
        discount_total: Decimal = Decimal("0.00"),
        tax_total: Decimal = Decimal("0.00"),
        grand_total: Decimal = Decimal("0.00"),
    ) -> Subscription:
        sub = Subscription(
            number=number,
            customer_id=customer_id,
            plan_id=plan_id,
            template_id=template_id,
            renewal_of_id=renewal_of_id,
            status=SubscriptionStatus.DRAFT.value,
            start_date=start_date,
            expiry_date=expiry_date,
            payment_term_id=payment_term_id,
            notes=notes.strip() if notes else None,
            subtotal=subtotal,
            discount_total=discount_total,
            tax_total=tax_total,
            grand_total=grand_total,
        )
        session.add(sub)
        session.flush()
        return sub

    def create_line(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        product_id: uuid.UUID,
        quantity: int,
        unit_price: Decimal,
        sort_order: int = 0,
        variant_ids: list[uuid.UUID] | None = None,
    ) -> SubscriptionLine:
        line = SubscriptionLine(
            subscription_id=subscription_id,
            product_id=product_id,
            quantity=max(1, quantity),
            unit_price=unit_price,
            sort_order=sort_order,
        )
        session.add(line)
        session.flush()

        if variant_ids:
            for vid in variant_ids:
                link = SubscriptionLineVariant(line_id=line.id, variant_id=vid)
                session.add(link)
            session.flush()

        return line

    def create_event(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        type: SubscriptionEventType | str,
        from_status: str | None = None,
        to_status: str | None = None,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SubscriptionEvent:
        event = SubscriptionEvent(
            subscription_id=subscription_id,
            type=type.value if hasattr(type, "value") else str(type),
            from_status=from_status,
            to_status=to_status,
            actor_user_id=actor_user_id,
            reason=reason,
            metadata_=metadata or {},
        )
        session.add(event)
        session.flush()
        return event

    def delete_draft(self, session: Session, subscription: Subscription) -> None:
        session.delete(subscription)
        session.flush()


subscription_repo = SubscriptionRepository()
