from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.pagination import KeysetPage, KeysetParams, apply_keyset_pagination, encode_cursor
from app.models.discount import Discount, DiscountAppliesTo, DiscountStatus, DiscountType
from app.models.product import Product


class DiscountRepository:
    def get_by_id(self, session: Session, discount_id: UUID) -> Discount | None:
        return session.scalar(
            select(Discount)
            .options(selectinload(Discount.products))
            .where(Discount.id == discount_id)
        )

    def get_by_name(self, session: Session, name: str) -> Discount | None:
        return session.scalar(select(Discount).where(Discount.name == name))

    def get_all_active_discounts(
        self, session: Session, on_date: date | None = None
    ) -> list[Discount]:
        d = on_date or datetime.now(UTC).date()
        query = (
            select(Discount)
            .options(selectinload(Discount.products))
            .where(
                Discount.is_active.is_(True),
                Discount.start_date <= d,
                Discount.end_date >= d,
                or_(
                    Discount.usage_limit.is_(None),
                    Discount.times_used < Discount.usage_limit,
                ),
            )
        )
        return list(session.scalars(query).all())

    def list_discounts(
        self,
        session: Session,
        params: KeysetParams,
        q: str | None = None,
        applies_to: DiscountAppliesTo | None = None,
        status: DiscountStatus | None = None,
        is_active: bool | None = None,
        today: date | None = None,
    ) -> KeysetPage[Discount]:
        current_date = today or datetime.now(UTC).date()
        query = select(Discount).options(selectinload(Discount.products))

        if is_active is not None:
            query = query.where(Discount.is_active == is_active)

        if applies_to is not None:
            query = query.where(Discount.applies_to == applies_to)

        if status is not None:
            if status == DiscountStatus.ARCHIVED:
                query = query.where(Discount.is_active.is_(False))
            elif status == DiscountStatus.ACTIVE:
                query = query.where(
                    Discount.is_active.is_(True),
                    Discount.start_date <= current_date,
                    Discount.end_date >= current_date,
                    or_(
                        Discount.usage_limit.is_(None),
                        Discount.times_used < Discount.usage_limit,
                    ),
                )
            elif status == DiscountStatus.SCHEDULED:
                query = query.where(
                    Discount.is_active.is_(True),
                    Discount.start_date > current_date,
                )
            elif status == DiscountStatus.EXPIRED:
                query = query.where(
                    Discount.is_active.is_(True),
                    Discount.end_date < current_date,
                )
            elif status == DiscountStatus.EXHAUSTED:
                query = query.where(
                    Discount.is_active.is_(True),
                    Discount.usage_limit.is_not(None),
                    Discount.times_used >= Discount.usage_limit,
                )

        if q and q.strip():
            search = f"%{q.strip().lower()}%"
            query = query.where(Discount.name.ilike(search))

        sort_column = Discount.created_at
        if params.sort_by == "name":
            sort_column = Discount.name
        elif params.sort_by == "start_date":
            sort_column = Discount.start_date
        elif params.sort_by == "end_date":
            sort_column = Discount.end_date

        paginated_query = apply_keyset_pagination(
            query=query,
            model=Discount,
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

    def create_discount(
        self,
        session: Session,
        name: str,
        type: DiscountType,
        value: Decimal,
        start_date: date,
        end_date: date,
        applies_to: DiscountAppliesTo,
        min_purchase_amount: Decimal | None = None,
        min_quantity: int | None = None,
        usage_limit: int | None = None,
        product_ids: list[UUID] | None = None,
    ) -> Discount:
        discount = Discount(
            name=name,
            type=type,
            value=value,
            start_date=start_date,
            end_date=end_date,
            applies_to=applies_to,
            min_purchase_amount=min_purchase_amount,
            min_quantity=min_quantity,
            usage_limit=usage_limit,
            times_used=0,
            is_active=True,
        )
        if product_ids and applies_to == DiscountAppliesTo.PRODUCTS:
            products = list(
                session.scalars(select(Product).where(Product.id.in_(product_ids))).all()
            )
            discount.products = products

        session.add(discount)
        session.flush()
        return discount

    def update_discount(
        self,
        session: Session,
        discount: Discount,
        name: str | None = None,
        type: DiscountType | None = None,
        value: Decimal | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        applies_to: DiscountAppliesTo | None = None,
        min_purchase_amount: Decimal | None = None,
        min_quantity: int | None = None,
        usage_limit: int | None = None,
        product_ids: list[UUID] | None = None,
    ) -> Discount:
        if name is not None:
            discount.name = name
        if type is not None:
            discount.type = type
        if value is not None:
            discount.value = value
        if start_date is not None:
            discount.start_date = start_date
        if end_date is not None:
            discount.end_date = end_date
        if applies_to is not None:
            discount.applies_to = applies_to
        if min_purchase_amount is not None:
            discount.min_purchase_amount = min_purchase_amount
        if min_quantity is not None:
            discount.min_quantity = min_quantity
        if usage_limit is not None:
            discount.usage_limit = usage_limit

        if product_ids is not None:
            if discount.applies_to == DiscountAppliesTo.PRODUCTS:
                products = list(
                    session.scalars(select(Product).where(Product.id.in_(product_ids))).all()
                )
                discount.products = products
            else:
                discount.products = []

        session.flush()
        return discount

    def archive_discount(self, session: Session, discount: Discount) -> Discount:
        discount.is_active = False
        session.flush()
        return discount

    def restore_discount(self, session: Session, discount: Discount) -> Discount:
        discount.is_active = True
        session.flush()
        return discount


discount_repo = DiscountRepository()
