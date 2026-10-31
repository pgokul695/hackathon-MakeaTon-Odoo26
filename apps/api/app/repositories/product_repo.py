from decimal import Decimal
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.pagination import KeysetPage, KeysetParams, apply_keyset_pagination, encode_cursor
from app.models.product import Product, ProductType, ProductVariant
from app.models.tax import Tax


class ProductRepository:
    def get_by_id(self, session: Session, product_id: UUID) -> Product | None:
        return session.scalar(
            select(Product)
            .options(selectinload(Product.variants), selectinload(Product.specific_taxes))
            .where(Product.id == product_id)
        )

    def get_by_sku(self, session: Session, sku: str) -> Product | None:
        return session.scalar(select(Product).where(Product.sku == sku))

    def list_products(
        self,
        session: Session,
        params: KeysetParams,
        q: str | None = None,
        product_type: ProductType | None = None,
        is_active: bool | None = None,
    ) -> KeysetPage[Product]:
        query = select(Product).options(
            selectinload(Product.variants),
            selectinload(Product.specific_taxes),
        )

        if is_active is not None:
            query = query.where(Product.is_active == is_active)

        if product_type is not None:
            query = query.where(Product.type == product_type)

        if q and q.strip():
            search = f"%{q.strip().lower()}%"
            query = query.where(
                or_(
                    Product.name.ilike(search),
                    Product.sku.ilike(search),
                )
            )

        # Apply sort column mapping
        sort_column = Product.created_at
        if params.sort_by == "name":
            sort_column = Product.name
        elif params.sort_by == "sales_price":
            sort_column = Product.sales_price

        paginated_query = apply_keyset_pagination(
            query=query,
            model=Product,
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

    def create_product(
        self,
        session: Session,
        name: str,
        sales_price: Decimal,
        cost_price: Decimal = Decimal("0.00"),
        sku: str | None = None,
        product_type: ProductType | None = None,
        type: ProductType | None = None,
        notes: str | None = None,
        specific_taxes: list[Tax] | None = None,
        specific_tax_ids: list[UUID] | None = None,
    ) -> Product:
        resolved_type = product_type or type or ProductType.SOFTWARE
        product = Product(
            name=name,
            sku=sku,
            type=resolved_type,
            sales_price=sales_price,
            cost_price=cost_price,
            notes=notes,
            is_active=True,
        )
        if specific_taxes:
            product.specific_taxes = specific_taxes
        elif specific_tax_ids:
            taxes = list(session.scalars(select(Tax).where(Tax.id.in_(specific_tax_ids))).all())
            product.specific_taxes = taxes

        session.add(product)
        session.flush()
        return product

    def update_product(
        self,
        session: Session,
        product: Product,
        name: str | None = None,
        sku: str | None = None,
        product_type: ProductType | None = None,
        type: ProductType | None = None,
        sales_price: Decimal | None = None,
        cost_price: Decimal | None = None,
        notes: str | None = None,
        is_active: bool | None = None,
        specific_taxes: list[Tax] | None = None,
        specific_tax_ids: list[UUID] | None = None,
    ) -> Product:
        if name is not None:
            product.name = name
        if sku is not None:
            product.sku = sku
        resolved_type = product_type or type
        if resolved_type is not None:
            product.type = resolved_type
        if sales_price is not None:
            product.sales_price = sales_price
        if cost_price is not None:
            product.cost_price = cost_price
        if notes is not None:
            product.notes = notes
        if is_active is not None:
            product.is_active = is_active
        if specific_taxes is not None:
            product.specific_taxes = specific_taxes
        elif specific_tax_ids is not None:
            taxes = list(session.scalars(select(Tax).where(Tax.id.in_(specific_tax_ids))).all())
            product.specific_taxes = taxes
        if specific_taxes is not None:
            product.specific_taxes = specific_taxes

        session.flush()
        return product

    # Variant methods
    def get_variant_by_id(self, session: Session, variant_id: UUID) -> ProductVariant | None:
        return session.scalar(select(ProductVariant).where(ProductVariant.id == variant_id))

    def get_variant_by_attr_val(
        self, session: Session, product_id: UUID, attribute: str, value: str
    ) -> ProductVariant | None:
        return session.scalar(
            select(ProductVariant).where(
                ProductVariant.product_id == product_id,
                ProductVariant.attribute == attribute,
                ProductVariant.value == value,
            )
        )

    def list_variants(
        self, session: Session, product_id: UUID, include_inactive: bool = True
    ) -> list[ProductVariant]:
        query = select(ProductVariant).where(ProductVariant.product_id == product_id)
        if not include_inactive:
            query = query.where(ProductVariant.is_active.is_(True))
        query = query.order_by(ProductVariant.attribute, ProductVariant.value)
        return list(session.scalars(query).all())

    def create_variant(
        self,
        session: Session,
        product_id: UUID,
        attribute: str,
        value: str,
        extra_price: Decimal = Decimal("0.00"),
    ) -> ProductVariant:
        variant = ProductVariant(
            product_id=product_id,
            attribute=attribute,
            value=value,
            extra_price=extra_price,
            is_active=True,
        )
        session.add(variant)
        session.flush()
        return variant

    def update_variant(
        self,
        session: Session,
        variant: ProductVariant,
        attribute: str | None = None,
        value: str | None = None,
        extra_price: Decimal | None = None,
        is_active: bool | None = None,
    ) -> ProductVariant:
        if attribute is not None:
            variant.attribute = attribute
        if value is not None:
            variant.value = value
        if extra_price is not None:
            variant.extra_price = extra_price
        if is_active is not None:
            variant.is_active = is_active

        session.flush()
        return variant

    def archive_variant(self, session: Session, variant: ProductVariant) -> ProductVariant:
        variant.is_active = False
        session.flush()
        return variant

    def restore_variant(self, session: Session, variant: ProductVariant) -> ProductVariant:
        variant.is_active = True
        session.flush()
        return variant

    def bulk_replace_variants(
        self, session: Session, product_id: UUID, variants: list[dict]
    ) -> list[ProductVariant]:
        # Delete existing variants
        existing_variants = list(
            session.scalars(
                select(ProductVariant).where(ProductVariant.product_id == product_id)
            ).all()
        )
        for v in existing_variants:
            session.delete(v)
        session.flush()

        new_variants: list[ProductVariant] = []
        for v_data in variants:
            new_v = ProductVariant(
                product_id=product_id,
                attribute=v_data["attribute"],
                value=v_data["value"],
                extra_price=v_data.get("extra_price", Decimal("0.00")),
                is_active=True,
            )
            session.add(new_v)
            new_variants.append(new_v)

        session.flush()
        return new_variants

    def get_active_products(self, session: Session) -> list[Product]:
        return list(
            session.scalars(
                select(Product)
                .options(selectinload(Product.variants), selectinload(Product.specific_taxes))
                .where(Product.is_active.is_(True))
                .order_by(Product.name)
            ).all()
        )

    def archive_product(self, session: Session, product: Product) -> Product:
        product.is_active = False
        session.flush()
        return product

    def restore_product(self, session: Session, product: Product) -> Product:
        product.is_active = True
        session.flush()
        return product


product_repo = ProductRepository()
