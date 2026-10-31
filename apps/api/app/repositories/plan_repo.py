from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.pagination import KeysetPage, KeysetParams, apply_keyset_pagination, encode_cursor
from app.models.plan import BillingPeriod, Plan, PlanAvailability


class PlanRepository:
    def get_by_id(self, session: Session, plan_id: UUID) -> Plan | None:
        return session.scalar(select(Plan).where(Plan.id == plan_id))

    def get_by_name(self, session: Session, name: str) -> Plan | None:
        return session.scalar(select(Plan).where(Plan.name == name))

    def get_active_plans(self, session: Session) -> list[Plan]:
        return list(
            session.scalars(select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.name)).all()
        )

    def list_plans(
        self,
        session: Session,
        params: KeysetParams,
        q: str | None = None,
        billing_period: BillingPeriod | None = None,
        availability: PlanAvailability | None = None,
        is_active: bool | None = None,
        today: date | None = None,
    ) -> KeysetPage[Plan]:
        current_date = today or datetime.now(UTC).date()
        query = select(Plan)

        if is_active is not None:
            query = query.where(Plan.is_active == is_active)

        if billing_period is not None:
            query = query.where(Plan.billing_period == billing_period)

        if availability is not None:
            if availability == PlanAvailability.ARCHIVED:
                query = query.where(Plan.is_active.is_(False))
            elif availability == PlanAvailability.AVAILABLE:
                query = query.where(
                    Plan.is_active.is_(True),
                    or_(Plan.available_from.is_(None), Plan.available_from <= current_date),
                    or_(Plan.available_to.is_(None), Plan.available_to >= current_date),
                )
            elif availability == PlanAvailability.SCHEDULED:
                query = query.where(
                    Plan.is_active.is_(True),
                    Plan.available_from.is_not(None),
                    Plan.available_from > current_date,
                )
            elif availability == PlanAvailability.EXPIRED:
                query = query.where(
                    Plan.is_active.is_(True),
                    Plan.available_to.is_not(None),
                    Plan.available_to < current_date,
                )

        if q and q.strip():
            search = f"%{q.strip().lower()}%"
            query = query.where(Plan.name.ilike(search))

        sort_column = Plan.created_at
        if params.sort_by == "name":
            sort_column = Plan.name
        elif params.sort_by == "price":
            sort_column = Plan.price

        paginated_query = apply_keyset_pagination(
            query=query,
            model=Plan,
            sort_column=sort_column,
            params=params,
        )

        results = list(session.scalars(paginated_query).all())
        has_more = len(results) > params.limit
        items = results[: params.limit]

        next_cursor = None
        if has_more and items:
            last_item = items[-1]
            last_val = getattr(last_item, sort_column.key)
            next_cursor = encode_cursor(last_val, last_item.id)

        return KeysetPage(items=items, next_cursor=next_cursor, has_more=has_more)

    def create_plan(
        self,
        session: Session,
        name: str,
        billing_period: BillingPeriod,
        price: Decimal = Decimal("0.00"),
        description: str | None = None,
        min_quantity: int = 1,
        available_from: date | None = None,
        available_to: date | None = None,
        auto_close: bool = False,
        closable: bool = True,
        pausable: bool = True,
        renewable: bool = True,
    ) -> Plan:
        plan = Plan(
            name=name,
            billing_period=billing_period,
            price=price,
            description=description,
            min_quantity=min_quantity,
            available_from=available_from,
            available_to=available_to,
            auto_close=auto_close,
            closable=closable,
            pausable=pausable,
            renewable=renewable,
            is_active=True,
        )
        session.add(plan)
        session.flush()
        return plan

    def update_plan(
        self,
        session: Session,
        plan: Plan,
        name: str | None = None,
        description: str | None = None,
        price: Decimal | None = None,
        billing_period: BillingPeriod | None = None,
        min_quantity: int | None = None,
        available_from: date | None = None,
        available_to: date | None = None,
        auto_close: bool | None = None,
        closable: bool | None = None,
        pausable: bool | None = None,
        renewable: bool | None = None,
    ) -> Plan:
        if name is not None:
            plan.name = name
        if description is not None:
            plan.description = description
        if price is not None:
            plan.price = price
        if billing_period is not None:
            plan.billing_period = billing_period
        if min_quantity is not None:
            plan.min_quantity = min_quantity
        if available_from is not None:
            plan.available_from = available_from
        if available_to is not None:
            plan.available_to = available_to
        if auto_close is not None:
            plan.auto_close = auto_close
        if closable is not None:
            plan.closable = closable
        if pausable is not None:
            plan.pausable = pausable
        if renewable is not None:
            plan.renewable = renewable

        session.flush()
        return plan

    def archive_plan(self, session: Session, plan: Plan) -> Plan:
        plan.is_active = False
        session.flush()
        return plan

    def restore_plan(self, session: Session, plan: Plan) -> Plan:
        plan.is_active = True
        session.flush()
        return plan


plan_repo = PlanRepository()
