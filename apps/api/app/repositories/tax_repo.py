from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.pagination import KeysetPage, KeysetParams, apply_keyset_pagination, encode_cursor
from app.models.tax import Tax, TaxScope


class TaxRepository:
    def get_by_id(self, session: Session, tax_id: UUID) -> Tax | None:
        return session.scalar(select(Tax).where(Tax.id == tax_id))

    def get_by_name(self, session: Session, name: str) -> Tax | None:
        return session.scalar(select(Tax).where(Tax.name == name))

    def get_all_active_taxes(self, session: Session) -> list[Tax]:
        return list(session.scalars(select(Tax).where(Tax.is_active.is_(True))).all())

    def list_taxes(
        self,
        session: Session,
        params: KeysetParams,
        q: str | None = None,
        scope: TaxScope | None = None,
        is_active: bool | None = None,
    ) -> KeysetPage[Tax]:
        query = select(Tax)

        if is_active is not None:
            query = query.where(Tax.is_active == is_active)

        if scope is not None:
            query = query.where(Tax.scope == scope)

        if q and q.strip():
            search = f"%{q.strip().lower()}%"
            query = query.where(Tax.name.ilike(search))

        sort_column = Tax.created_at
        if params.sort_by == "name":
            sort_column = Tax.name
        elif params.sort_by == "rate_percent":
            sort_column = Tax.rate_percent

        paginated_query = apply_keyset_pagination(
            query=query,
            model=Tax,
            sort_column=sort_column,
            params=params,
        )

        results = list(session.scalars(paginated_query).all())
        has_more = len(results) > params.limit
        items = results[: params.limit]

        next_cursor = None
        if has_more and items:
            last_item = items[-1]
            last_sort_val = getattr(last_item, params.sort_by, last_item.created_at)
            next_cursor = encode_cursor(last_sort_val, last_item.id)

        return KeysetPage(items=items, next_cursor=next_cursor, has_more=has_more)

    def create_tax(
        self,
        session: Session,
        name: str,
        rate_percent: Decimal,
        price_included: bool = False,
        scope: TaxScope = TaxScope.ALL,
        product_types: list[str] | None = None,
        specific_product_ids: list[UUID] | None = None,
    ) -> Tax:
        from app.models.product import Product

        tax = Tax(
            name=name,
            rate_percent=rate_percent,
            price_included=price_included,
            scope=scope,
            product_types=product_types,
            is_active=True,
        )
        if specific_product_ids:
            products = list(
                session.scalars(select(Product).where(Product.id.in_(specific_product_ids))).all()
            )
            tax.specific_products = products

        session.add(tax)
        session.flush()
        return tax

    def update_tax(
        self,
        session: Session,
        tax: Tax,
        name: str | None = None,
        rate_percent: Decimal | None = None,
        price_included: bool | None = None,
        scope: TaxScope | None = None,
        product_types: list[str] | None = None,
        specific_product_ids: list[UUID] | None = None,
        is_active: bool | None = None,
    ) -> Tax:
        from app.models.product import Product

        if name is not None:
            tax.name = name
        if rate_percent is not None:
            tax.rate_percent = rate_percent
        if price_included is not None:
            tax.price_included = price_included
        if scope is not None:
            tax.scope = scope
        if product_types is not None:
            tax.product_types = product_types
        if specific_product_ids is not None:
            products = list(
                session.scalars(select(Product).where(Product.id.in_(specific_product_ids))).all()
            )
            tax.specific_products = products
        if is_active is not None:
            tax.is_active = is_active

        session.flush()
        return tax


tax_repo = TaxRepository()
