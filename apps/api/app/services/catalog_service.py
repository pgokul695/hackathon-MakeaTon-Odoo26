from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.discount import Discount, DiscountAppliesTo, DiscountType
from app.models.plan import BillingPeriod, Plan
from app.models.product import Product, ProductType, ProductVariant
from app.models.quotation_template import QuotationTemplate, QuotationTemplateLine
from app.models.tax import Tax, TaxScope
from app.repositories import (
    audit_repo,
    discount_repo,
    plan_repo,
    product_repo,
    quotation_template_repo,
    tax_repo,
)
from app.schemas.catalog_lookups import (
    CatalogLookupsResponse,
    LookupPlanItem,
    LookupProductItem,
    LookupTaxItem,
)
from app.schemas.product import ProductVariantCreate


class CatalogService:
    def __init__(self) -> None:
        self.product_repo = product_repo
        self.tax_repo = tax_repo
        self.discount_repo = discount_repo
        self.plan_repo = plan_repo
        self.template_repo = quotation_template_repo
        self.audit_repo = audit_repo

    # -------------------------------------------------------------------------
    # PRODUCTS
    # -------------------------------------------------------------------------

    def create_product(
        self,
        session: Session,
        actor_id: UUID | None,
        name: str,
        type: ProductType,
        sales_price: Decimal,
        cost_price: Decimal = Decimal("0.00"),
        sku: str | None = None,
        notes: str | None = None,
        variants: list[ProductVariantCreate] | None = None,
        specific_tax_ids: list[UUID] | None = None,
    ) -> Product:
        if sku and sku.strip():
            existing = self.product_repo.get_by_sku(session, sku.strip())
            if existing:
                raise ConflictError(
                    f"Product with SKU '{sku}' already exists",
                    code="SKU_ALREADY_EXISTS",
                )

        product = self.product_repo.create_product(
            session=session,
            name=name,
            type=type,
            sales_price=sales_price,
            cost_price=cost_price,
            sku=sku.strip() if sku else None,
            notes=notes,
            specific_tax_ids=specific_tax_ids,
        )

        if variants:
            # Check unique (attribute, value)
            seen_attrs: set[tuple[str, str]] = set()
            for v in variants:
                key = (v.attribute.strip().lower(), v.value.strip().lower())
                if key in seen_attrs:
                    raise ConflictError(
                        f"Duplicate variant '{v.attribute}: {v.value}' in creation payload",
                        code="VARIANT_ALREADY_EXISTS",
                    )
                seen_attrs.add(key)
                self.product_repo.create_variant(
                    session=session,
                    product_id=product.id,
                    attribute=v.attribute.strip(),
                    value=v.value.strip(),
                    extra_price=v.extra_price,
                )

        session.flush()
        session.refresh(product)

        self.audit_repo.record(
            session=session,
            action="catalog.product.create",
            entity_type="product",
            actor_user_id=actor_id,
            entity_id=str(product.id),
            metadata={
                "before": None,
                "after": {
                    "id": str(product.id),
                    "name": product.name,
                    "sku": product.sku,
                    "type": product.type.value,
                    "sales_price": str(product.sales_price),
                    "cost_price": str(product.cost_price),
                },
            },
        )
        return product

    def update_product(
        self,
        session: Session,
        actor_id: UUID | None,
        product_id: UUID,
        name: str | None = None,
        sku: str | None = None,
        type: ProductType | None = None,
        sales_price: Decimal | None = None,
        cost_price: Decimal | None = None,
        notes: str | None = None,
        specific_tax_ids: list[UUID] | None = None,
    ) -> Product:
        product = self.product_repo.get_by_id(session, product_id)
        if not product:
            raise NotFoundError(f"Product '{product_id}' not found")

        if sku is not None and sku.strip():
            existing = self.product_repo.get_by_sku(session, sku.strip())
            if existing and existing.id != product.id:
                raise ConflictError(
                    f"Product with SKU '{sku}' already exists",
                    code="SKU_ALREADY_EXISTS",
                )

        before = {
            "name": product.name,
            "sku": product.sku,
            "type": product.type.value,
            "sales_price": str(product.sales_price),
            "cost_price": str(product.cost_price),
        }

        updated = self.product_repo.update_product(
            session=session,
            product=product,
            name=name,
            sku=sku.strip() if sku else None if sku == "" else sku,
            type=type,
            sales_price=sales_price,
            cost_price=cost_price,
            notes=notes,
            specific_tax_ids=specific_tax_ids,
        )

        after = {
            "name": updated.name,
            "sku": updated.sku,
            "type": updated.type.value,
            "sales_price": str(updated.sales_price),
            "cost_price": str(updated.cost_price),
        }

        self.audit_repo.record(
            session=session,
            action="catalog.product.update",
            entity_type="product",
            actor_user_id=actor_id,
            entity_id=str(product.id),
            metadata={"before": before, "after": after},
        )
        return updated

    def archive_product(self, session: Session, actor_id: UUID | None, product_id: UUID) -> Product:
        product = self.product_repo.get_by_id(session, product_id)
        if not product:
            raise NotFoundError(f"Product '{product_id}' not found")

        active_templates = self.template_repo.find_active_templates_referencing_product(
            session, product.id
        )
        if active_templates:
            t_names = ", ".join(active_templates)
            raise ConflictError(
                f"Cannot archive product '{product.name}' because it is referenced by "
                f"active quotation template(s): {t_names}",
                code="REFERENCED_BY_ACTIVE_TEMPLATE",
                details={"referencing_templates": active_templates},
            )

        self.product_repo.archive_product(session, product)
        self.audit_repo.record(
            session=session,
            action="catalog.product.archive",
            entity_type="product",
            actor_user_id=actor_id,
            entity_id=str(product.id),
            metadata={"before": {"is_active": True}, "after": {"is_active": False}},
        )
        return product

    def restore_product(self, session: Session, actor_id: UUID | None, product_id: UUID) -> Product:
        product = self.product_repo.get_by_id(session, product_id)
        if not product:
            raise NotFoundError(f"Product '{product_id}' not found")

        self.product_repo.restore_product(session, product)
        self.audit_repo.record(
            session=session,
            action="catalog.product.restore",
            entity_type="product",
            actor_user_id=actor_id,
            entity_id=str(product.id),
            metadata={"before": {"is_active": False}, "after": {"is_active": True}},
        )
        return product

    # -------------------------------------------------------------------------
    # VARIANTS
    # -------------------------------------------------------------------------

    def create_variant(
        self,
        session: Session,
        actor_id: UUID | None,
        product_id: UUID,
        attribute: str,
        value: str,
        extra_price: Decimal = Decimal("0.00"),
    ) -> ProductVariant:
        product = self.product_repo.get_by_id(session, product_id)
        if not product:
            raise NotFoundError(f"Product '{product_id}' not found")

        # Check existing variant
        for v in product.variants:
            if (
                v.attribute.lower() == attribute.strip().lower()
                and v.value.lower() == value.strip().lower()
            ):
                raise ConflictError(
                    f"Variant '{attribute}: {value}' already exists for this product",
                    code="VARIANT_ALREADY_EXISTS",
                )

        variant = self.product_repo.create_variant(
            session=session,
            product_id=product_id,
            attribute=attribute.strip(),
            value=value.strip(),
            extra_price=extra_price,
        )

        self.audit_repo.record(
            session=session,
            action="catalog.product_variant.create",
            entity_type="product_variant",
            actor_user_id=actor_id,
            entity_id=str(variant.id),
            metadata={
                "before": None,
                "after": {
                    "product_id": str(product_id),
                    "attribute": variant.attribute,
                    "value": variant.value,
                    "extra_price": str(variant.extra_price),
                },
            },
        )
        return variant

    def update_variant(
        self,
        session: Session,
        actor_id: UUID | None,
        variant_id: UUID,
        attribute: str | None = None,
        value: str | None = None,
        extra_price: Decimal | None = None,
    ) -> ProductVariant:
        variant = self.product_repo.get_variant_by_id(session, variant_id)
        if not variant:
            raise NotFoundError(f"Variant '{variant_id}' not found")

        new_attr = attribute.strip() if attribute else variant.attribute
        new_val = value.strip() if value else variant.value

        # Check uniqueness if changed
        is_changed = (
            new_attr.lower() != variant.attribute.lower()
            or new_val.lower() != variant.value.lower()
        )
        if is_changed:
            product = self.product_repo.get_by_id(session, variant.product_id)
            if product:
                for v in product.variants:
                    if (
                        v.id != variant.id
                        and v.attribute.lower() == new_attr.lower()
                        and v.value.lower() == new_val.lower()
                    ):
                        raise ConflictError(
                            f"Variant '{new_attr}: {new_val}' already exists for this product",
                            code="VARIANT_ALREADY_EXISTS",
                        )

        before = {
            "attribute": variant.attribute,
            "value": variant.value,
            "extra_price": str(variant.extra_price),
        }

        updated = self.product_repo.update_variant(
            session=session,
            variant=variant,
            attribute=attribute,
            value=value,
            extra_price=extra_price,
        )

        after = {
            "attribute": updated.attribute,
            "value": updated.value,
            "extra_price": str(updated.extra_price),
        }

        self.audit_repo.record(
            session=session,
            action="catalog.product_variant.update",
            entity_type="product_variant",
            actor_user_id=actor_id,
            entity_id=str(variant.id),
            metadata={"before": before, "after": after},
        )
        return updated

    def archive_variant(
        self, session: Session, actor_id: UUID | None, variant_id: UUID
    ) -> ProductVariant:
        variant = self.product_repo.get_variant_by_id(session, variant_id)
        if not variant:
            raise NotFoundError(f"Variant '{variant_id}' not found")

        active_templates = self.template_repo.find_active_templates_referencing_variant(
            session, variant.id
        )
        if active_templates:
            t_names = ", ".join(active_templates)
            raise ConflictError(
                f"Cannot archive variant '{variant.attribute}: {variant.value}' because it is "
                f"referenced by active quotation template(s): {t_names}",
                code="REFERENCED_BY_ACTIVE_TEMPLATE",
                details={"referencing_templates": active_templates},
            )

        self.product_repo.archive_variant(session, variant)
        self.audit_repo.record(
            session=session,
            action="catalog.product_variant.archive",
            entity_type="product_variant",
            actor_user_id=actor_id,
            entity_id=str(variant.id),
            metadata={"before": {"is_active": True}, "after": {"is_active": False}},
        )
        return variant

    def restore_variant(
        self, session: Session, actor_id: UUID | None, variant_id: UUID
    ) -> ProductVariant:
        variant = self.product_repo.get_variant_by_id(session, variant_id)
        if not variant:
            raise NotFoundError(f"Variant '{variant_id}' not found")

        self.product_repo.restore_variant(session, variant)
        self.audit_repo.record(
            session=session,
            action="catalog.product_variant.restore",
            entity_type="product_variant",
            actor_user_id=actor_id,
            entity_id=str(variant.id),
            metadata={"before": {"is_active": False}, "after": {"is_active": True}},
        )
        return variant

    def bulk_replace_variants(
        self,
        session: Session,
        actor_id: UUID | None,
        product_id: UUID,
        variants_in: list[ProductVariantCreate],
    ) -> list[ProductVariant]:
        product = self.product_repo.get_by_id(session, product_id)
        if not product:
            raise NotFoundError(f"Product '{product_id}' not found")

        # Validate unique (attribute, value)
        seen: set[tuple[str, str]] = set()
        for v in variants_in:
            key = (v.attribute.strip().lower(), v.value.strip().lower())
            if key in seen:
                raise ConflictError(
                    f"Duplicate variant '{v.attribute}: {v.value}' in payload",
                    code="VARIANT_ALREADY_EXISTS",
                )
            seen.add(key)

        # Check existing variants for references before removing
        for existing_v in product.variants:
            active_templates = self.template_repo.find_active_templates_referencing_variant(
                session, existing_v.id
            )
            if active_templates:
                t_names = ", ".join(active_templates)
                raise ConflictError(
                    f"Cannot replace variants: variant '{existing_v.attribute}: "
                    f"{existing_v.value}' is referenced by active quotation "
                    f"template(s): {t_names}",
                    code="REFERENCED_BY_ACTIVE_TEMPLATE",
                    details={"referencing_templates": active_templates},
                )

        new_variants = self.product_repo.bulk_replace_variants(
            session=session,
            product_id=product_id,
            variants=[
                {
                    "attribute": v.attribute.strip(),
                    "value": v.value.strip(),
                    "extra_price": v.extra_price,
                }
                for v in variants_in
            ],
        )

        self.audit_repo.record(
            session=session,
            action="catalog.product.bulk_replace_variants",
            entity_type="product",
            actor_user_id=actor_id,
            entity_id=str(product_id),
            metadata={"count": len(new_variants)},
        )
        return new_variants

    # -------------------------------------------------------------------------
    # TAXES
    # -------------------------------------------------------------------------

    def create_tax(
        self,
        session: Session,
        actor_id: UUID | None,
        name: str,
        rate_percent: Decimal,
        price_included: bool = False,
        scope: TaxScope = TaxScope.ALL,
        product_types: list[str] | None = None,
        specific_product_ids: list[UUID] | None = None,
    ) -> Tax:
        existing = self.tax_repo.get_by_name(session, name.strip())
        if existing:
            raise ConflictError(
                f"Tax with name '{name}' already exists",
                code="TAX_NAME_ALREADY_EXISTS",
            )

        tax = self.tax_repo.create_tax(
            session=session,
            name=name.strip(),
            rate_percent=rate_percent,
            price_included=price_included,
            scope=scope,
            product_types=product_types,
            specific_product_ids=specific_product_ids,
        )

        self.audit_repo.record(
            session=session,
            action="catalog.tax.create",
            entity_type="tax",
            actor_user_id=actor_id,
            entity_id=str(tax.id),
            metadata={
                "before": None,
                "after": {
                    "name": tax.name,
                    "rate_percent": str(tax.rate_percent),
                    "price_included": tax.price_included,
                    "scope": tax.scope.value,
                },
            },
        )
        return tax

    def update_tax(
        self,
        session: Session,
        actor_id: UUID | None,
        tax_id: UUID,
        name: str | None = None,
        rate_percent: Decimal | None = None,
        price_included: bool | None = None,
        scope: TaxScope | None = None,
        product_types: list[str] | None = None,
        specific_product_ids: list[UUID] | None = None,
    ) -> Tax:
        tax = self.tax_repo.get_by_id(session, tax_id)
        if not tax:
            raise NotFoundError(f"Tax '{tax_id}' not found")

        if name is not None and name.strip():
            existing = self.tax_repo.get_by_name(session, name.strip())
            if existing and existing.id != tax.id:
                raise ConflictError(
                    f"Tax with name '{name}' already exists",
                    code="TAX_NAME_ALREADY_EXISTS",
                )

        before = {
            "name": tax.name,
            "rate_percent": str(tax.rate_percent),
            "price_included": tax.price_included,
            "scope": tax.scope.value,
        }

        updated = self.tax_repo.update_tax(
            session=session,
            tax=tax,
            name=name.strip() if name else None,
            rate_percent=rate_percent,
            price_included=price_included,
            scope=scope,
            product_types=product_types,
            specific_product_ids=specific_product_ids,
        )

        after = {
            "name": updated.name,
            "rate_percent": str(updated.rate_percent),
            "price_included": updated.price_included,
            "scope": updated.scope.value,
        }

        self.audit_repo.record(
            session=session,
            action="catalog.tax.update",
            entity_type="tax",
            actor_user_id=actor_id,
            entity_id=str(tax.id),
            metadata={"before": before, "after": after},
        )
        return updated

    def archive_tax(self, session: Session, actor_id: UUID | None, tax_id: UUID) -> Tax:
        tax = self.tax_repo.get_by_id(session, tax_id)
        if not tax:
            raise NotFoundError(f"Tax '{tax_id}' not found")

        self.tax_repo.archive_tax(session, tax)
        self.audit_repo.record(
            session=session,
            action="catalog.tax.archive",
            entity_type="tax",
            actor_user_id=actor_id,
            entity_id=str(tax.id),
            metadata={"before": {"is_active": True}, "after": {"is_active": False}},
        )
        return tax

    def restore_tax(self, session: Session, actor_id: UUID | None, tax_id: UUID) -> Tax:
        tax = self.tax_repo.get_by_id(session, tax_id)
        if not tax:
            raise NotFoundError(f"Tax '{tax_id}' not found")

        self.tax_repo.restore_tax(session, tax)
        self.audit_repo.record(
            session=session,
            action="catalog.tax.restore",
            entity_type="tax",
            actor_user_id=actor_id,
            entity_id=str(tax.id),
            metadata={"before": {"is_active": False}, "after": {"is_active": True}},
        )
        return tax

    # -------------------------------------------------------------------------
    # DISCOUNTS
    # -------------------------------------------------------------------------

    def create_discount(
        self,
        session: Session,
        actor_id: UUID | None,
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
        if end_date < start_date:
            raise ValidationError("End date must be greater than or equal to start date")

        if value <= Decimal("0"):
            raise ValidationError("Discount value must be greater than 0")

        if type == DiscountType.PERCENTAGE and value > Decimal("100.00"):
            raise ValidationError("Percentage discount cannot exceed 100%")

        if applies_to == DiscountAppliesTo.PRODUCTS and not product_ids:
            raise ValidationError(
                "At least one product must be selected for products-scope discount"
            )

        discount = self.discount_repo.create_discount(
            session=session,
            name=name.strip(),
            type=type,
            value=value,
            start_date=start_date,
            end_date=end_date,
            applies_to=applies_to,
            min_purchase_amount=min_purchase_amount,
            min_quantity=min_quantity,
            usage_limit=usage_limit,
            product_ids=product_ids,
        )

        self.audit_repo.record(
            session=session,
            action="catalog.discount.create",
            entity_type="discount",
            actor_user_id=actor_id,
            entity_id=str(discount.id),
            metadata={
                "before": None,
                "after": {
                    "name": discount.name,
                    "type": discount.type.value,
                    "value": str(discount.value),
                    "applies_to": discount.applies_to.value,
                },
            },
        )
        return discount

    def update_discount(
        self,
        session: Session,
        actor_id: UUID | None,
        discount_id: UUID,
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
        discount = self.discount_repo.get_by_id(session, discount_id)
        if not discount:
            raise NotFoundError(f"Discount '{discount_id}' not found")

        effective_start = start_date or discount.start_date
        effective_end = end_date or discount.end_date
        if effective_end < effective_start:
            raise ValidationError("End date must be greater than or equal to start date")

        effective_type = type or discount.type
        effective_val = value if value is not None else discount.value
        if effective_val <= Decimal("0"):
            raise ValidationError("Discount value must be greater than 0")

        if effective_type == DiscountType.PERCENTAGE and effective_val > Decimal("100.00"):
            raise ValidationError("Percentage discount cannot exceed 100%")

        effective_applies_to = applies_to or discount.applies_to
        if effective_applies_to == DiscountAppliesTo.PRODUCTS:
            prods = product_ids if product_ids is not None else [p.id for p in discount.products]
            if not prods:
                raise ValidationError(
                    "At least one product must be selected for products-scope discount"
                )

        before = {
            "name": discount.name,
            "type": discount.type.value,
            "value": str(discount.value),
            "applies_to": discount.applies_to.value,
        }

        updated = self.discount_repo.update_discount(
            session=session,
            discount=discount,
            name=name.strip() if name else None,
            type=type,
            value=value,
            start_date=start_date,
            end_date=end_date,
            applies_to=applies_to,
            min_purchase_amount=min_purchase_amount,
            min_quantity=min_quantity,
            usage_limit=usage_limit,
            product_ids=product_ids,
        )

        after = {
            "name": updated.name,
            "type": updated.type.value,
            "value": str(updated.value),
            "applies_to": updated.applies_to.value,
        }

        self.audit_repo.record(
            session=session,
            action="catalog.discount.update",
            entity_type="discount",
            actor_user_id=actor_id,
            entity_id=str(discount.id),
            metadata={"before": before, "after": after},
        )
        return updated

    def archive_discount(
        self, session: Session, actor_id: UUID | None, discount_id: UUID
    ) -> Discount:
        discount = self.discount_repo.get_by_id(session, discount_id)
        if not discount:
            raise NotFoundError(f"Discount '{discount_id}' not found")

        self.discount_repo.archive_discount(session, discount)
        self.audit_repo.record(
            session=session,
            action="catalog.discount.archive",
            entity_type="discount",
            actor_user_id=actor_id,
            entity_id=str(discount.id),
            metadata={"before": {"is_active": True}, "after": {"is_active": False}},
        )
        return discount

    def restore_discount(
        self, session: Session, actor_id: UUID | None, discount_id: UUID
    ) -> Discount:
        discount = self.discount_repo.get_by_id(session, discount_id)
        if not discount:
            raise NotFoundError(f"Discount '{discount_id}' not found")

        self.discount_repo.restore_discount(session, discount)
        self.audit_repo.record(
            session=session,
            action="catalog.discount.restore",
            entity_type="discount",
            actor_user_id=actor_id,
            entity_id=str(discount.id),
            metadata={"before": {"is_active": False}, "after": {"is_active": True}},
        )
        return discount

    # -------------------------------------------------------------------------
    # PLANS
    # -------------------------------------------------------------------------

    def create_plan(
        self,
        session: Session,
        actor_id: UUID | None,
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
        if price < Decimal("0.00"):
            raise ValidationError("Plan recurring fee cannot be negative")
        if min_quantity < 1:
            raise ValidationError("Plan min_quantity must be at least 1")
        if available_from and available_to and available_to < available_from:
            raise ValidationError("available_to must be greater than or equal to available_from")

        plan = self.plan_repo.create_plan(
            session=session,
            name=name.strip(),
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
        )

        self.audit_repo.record(
            session=session,
            action="catalog.plan.create",
            entity_type="plan",
            actor_user_id=actor_id,
            entity_id=str(plan.id),
            metadata={
                "before": None,
                "after": {
                    "name": plan.name,
                    "billing_period": plan.billing_period.value,
                    "price": str(plan.price),
                    "min_quantity": plan.min_quantity,
                },
            },
        )
        return plan

    def update_plan(
        self,
        session: Session,
        actor_id: UUID | None,
        plan_id: UUID,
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
        plan = self.plan_repo.get_by_id(session, plan_id)
        if not plan:
            raise NotFoundError(f"Plan '{plan_id}' not found")

        if price is not None and price < Decimal("0.00"):
            raise ValidationError("Plan recurring fee cannot be negative")
        if min_quantity is not None and min_quantity < 1:
            raise ValidationError("Plan min_quantity must be at least 1")

        eff_from = available_from if available_from is not None else plan.available_from
        eff_to = available_to if available_to is not None else plan.available_to
        if eff_from and eff_to and eff_to < eff_from:
            raise ValidationError("available_to must be greater than or equal to available_from")

        before = {
            "name": plan.name,
            "billing_period": plan.billing_period.value,
            "price": str(plan.price),
            "min_quantity": plan.min_quantity,
        }

        updated = self.plan_repo.update_plan(
            session=session,
            plan=plan,
            name=name.strip() if name else None,
            description=description,
            price=price,
            billing_period=billing_period,
            min_quantity=min_quantity,
            available_from=available_from,
            available_to=available_to,
            auto_close=auto_close,
            closable=closable,
            pausable=pausable,
            renewable=renewable,
        )

        after = {
            "name": updated.name,
            "billing_period": updated.billing_period.value,
            "price": str(updated.price),
            "min_quantity": updated.min_quantity,
        }

        self.audit_repo.record(
            session=session,
            action="catalog.plan.update",
            entity_type="plan",
            actor_user_id=actor_id,
            entity_id=str(plan.id),
            metadata={"before": before, "after": after},
        )
        return updated

    def archive_plan(self, session: Session, actor_id: UUID | None, plan_id: UUID) -> Plan:
        plan = self.plan_repo.get_by_id(session, plan_id)
        if not plan:
            raise NotFoundError(f"Plan '{plan_id}' not found")

        active_templates = self.template_repo.find_active_templates_referencing_plan(
            session, plan.id
        )
        if active_templates:
            t_names = ", ".join(active_templates)
            raise ConflictError(
                f"Cannot archive plan '{plan.name}' because it is referenced by "
                f"active quotation template(s): {t_names}",
                code="REFERENCED_BY_ACTIVE_TEMPLATE",
                details={"referencing_templates": active_templates},
            )

        self.plan_repo.archive_plan(session, plan)
        self.audit_repo.record(
            session=session,
            action="catalog.plan.archive",
            entity_type="plan",
            actor_user_id=actor_id,
            entity_id=str(plan.id),
            metadata={"before": {"is_active": True}, "after": {"is_active": False}},
        )
        return plan

    def restore_plan(self, session: Session, actor_id: UUID | None, plan_id: UUID) -> Plan:
        plan = self.plan_repo.get_by_id(session, plan_id)
        if not plan:
            raise NotFoundError(f"Plan '{plan_id}' not found")

        self.plan_repo.restore_plan(session, plan)
        self.audit_repo.record(
            session=session,
            action="catalog.plan.restore",
            entity_type="plan",
            actor_user_id=actor_id,
            entity_id=str(plan.id),
            metadata={"before": {"is_active": False}, "after": {"is_active": True}},
        )
        return plan

    # -------------------------------------------------------------------------
    # QUOTATION TEMPLATES
    # -------------------------------------------------------------------------

    def create_template(
        self,
        session: Session,
        actor_id: UUID | None,
        name: str,
        plan_id: UUID,
        validity_days: int = 30,
        description: str | None = None,
    ) -> QuotationTemplate:
        plan = self.plan_repo.get_by_id(session, plan_id)
        if not plan:
            raise NotFoundError(f"Plan '{plan_id}' not found")
        if not plan.is_active:
            raise ValidationError("Cannot create template with an archived plan")
        if validity_days < 1:
            raise ValidationError("validity_days must be at least 1")

        template = self.template_repo.create_template(
            session=session,
            name=name.strip(),
            plan_id=plan_id,
            validity_days=validity_days,
            description=description,
        )

        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template.create",
            entity_type="quotation_template",
            actor_user_id=actor_id,
            entity_id=str(template.id),
            metadata={
                "before": None,
                "after": {
                    "name": template.name,
                    "plan_id": str(template.plan_id),
                    "validity_days": template.validity_days,
                },
            },
        )
        return template

    def update_template(
        self,
        session: Session,
        actor_id: UUID | None,
        template_id: UUID,
        name: str | None = None,
        plan_id: UUID | None = None,
        validity_days: int | None = None,
        description: str | None = None,
    ) -> QuotationTemplate:
        template = self.template_repo.get_by_id(session, template_id)
        if not template:
            raise NotFoundError(f"Quotation template '{template_id}' not found")

        if plan_id is not None:
            plan = self.plan_repo.get_by_id(session, plan_id)
            if not plan:
                raise NotFoundError(f"Plan '{plan_id}' not found")
            if not plan.is_active:
                raise ValidationError("Cannot associate an archived plan")
            # Verify existing lines comply with new plan min_quantity
            for line in template.lines:
                if line.quantity < plan.min_quantity:
                    raise ValidationError(
                        f"Line for product '{line.product.name}' has quantity "
                        f"{line.quantity}, which is less than new plan's min_quantity "
                        f"of {plan.min_quantity}"
                    )

        if validity_days is not None and validity_days < 1:
            raise ValidationError("validity_days must be at least 1")

        before = {
            "name": template.name,
            "plan_id": str(template.plan_id),
            "validity_days": template.validity_days,
        }

        updated = self.template_repo.update_template(
            session=session,
            template=template,
            name=name.strip() if name else None,
            plan_id=plan_id,
            validity_days=validity_days,
            description=description,
        )

        after = {
            "name": updated.name,
            "plan_id": str(updated.plan_id),
            "validity_days": updated.validity_days,
        }

        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template.update",
            entity_type="quotation_template",
            actor_user_id=actor_id,
            entity_id=str(template.id),
            metadata={"before": before, "after": after},
        )
        return updated

    def duplicate_template(
        self, session: Session, actor_id: UUID | None, template_id: UUID
    ) -> QuotationTemplate:
        source = self.template_repo.get_by_id(session, template_id)
        if not source:
            raise NotFoundError(f"Quotation template '{template_id}' not found")

        new_name = f"{source.name} (Copy)"
        # Check uniqueness of duplicate name
        existing = self.template_repo.get_by_name(session, new_name)
        if existing:
            new_name = f"{source.name} (Copy {datetime.now(UTC).strftime('%Y%m%d%H%M%S')})"

        duplicated = self.template_repo.duplicate_template(
            session=session,
            source_template=source,
            new_name=new_name,
        )

        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template.duplicate",
            entity_type="quotation_template",
            actor_user_id=actor_id,
            entity_id=str(duplicated.id),
            metadata={
                "source_template_id": str(source.id),
                "duplicated_template_id": str(duplicated.id),
            },
        )
        return duplicated

    def archive_template(
        self, session: Session, actor_id: UUID | None, template_id: UUID
    ) -> QuotationTemplate:
        template = self.template_repo.get_by_id(session, template_id)
        if not template:
            raise NotFoundError(f"Quotation template '{template_id}' not found")

        self.template_repo.archive_template(session, template)
        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template.archive",
            entity_type="quotation_template",
            actor_user_id=actor_id,
            entity_id=str(template.id),
            metadata={"before": {"is_active": True}, "after": {"is_active": False}},
        )
        return template

    def restore_template(
        self, session: Session, actor_id: UUID | None, template_id: UUID
    ) -> QuotationTemplate:
        template = self.template_repo.get_by_id(session, template_id)
        if not template:
            raise NotFoundError(f"Quotation template '{template_id}' not found")

        # Validation: at least one line to activate a template
        if not template.lines:
            raise ValidationError("Quotation template must have at least one line to be activated")

        # Ensure plan is active
        if not template.plan.is_active:
            raise ValidationError(
                f"Cannot restore template because associated plan '{template.plan.name}' "
                "is archived"
            )

        # Ensure all lines' products and variants are active
        for line in template.lines:
            if not line.product.is_active:
                raise ValidationError(
                    f"Cannot restore template because product '{line.product.name}' is archived"
                )
            for v in line.selected_variants:
                if not v.is_active:
                    raise ValidationError(
                        f"Cannot restore template because variant '{v.attribute}: {v.value}' "
                        "is archived"
                    )

        self.template_repo.restore_template(session, template)
        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template.restore",
            entity_type="quotation_template",
            actor_user_id=actor_id,
            entity_id=str(template.id),
            metadata={"before": {"is_active": False}, "after": {"is_active": True}},
        )
        return template

    # -------------------------------------------------------------------------
    # TEMPLATE LINES
    # -------------------------------------------------------------------------

    def add_template_line(
        self,
        session: Session,
        actor_id: UUID | None,
        template_id: UUID,
        product_id: UUID,
        quantity: int = 1,
        unit_price_override: Decimal | None = None,
        sort_order: int = 0,
        variant_ids: list[UUID] | None = None,
    ) -> QuotationTemplateLine:
        template = self.template_repo.get_by_id(session, template_id)
        if not template:
            raise NotFoundError(f"Quotation template '{template_id}' not found")

        product = self.product_repo.get_by_id(session, product_id)
        if not product:
            raise NotFoundError(f"Product '{product_id}' not found")
        if not product.is_active:
            raise ValidationError(f"Cannot add archived product '{product.name}' to template")

        # Check line quantity >= plan.min_quantity
        if quantity < template.plan.min_quantity:
            raise ValidationError(
                f"Line quantity ({quantity}) must be greater than or equal to plan's "
                f"min_quantity ({template.plan.min_quantity})"
            )

        if unit_price_override is not None and unit_price_override < Decimal("0.00"):
            raise ValidationError("unit_price_override cannot be negative")

        # Validate variants
        if variant_ids:
            product_variant_map = {v.id: v for v in product.variants}
            seen_attrs: set[str] = set()
            for v_id in variant_ids:
                if v_id not in product_variant_map:
                    raise ValidationError(
                        f"Variant '{v_id}' does not belong to product '{product.name}'"
                    )
                v = product_variant_map[v_id]
                if not v.is_active:
                    raise ValidationError(
                        f"Cannot add archived variant '{v.attribute}: {v.value}' to template"
                    )
                if v.attribute.lower() in seen_attrs:
                    raise ValidationError(
                        "At most one value per attribute allowed. Duplicate attribute: "
                        f"'{v.attribute}'"
                    )
                seen_attrs.add(v.attribute.lower())

        line = self.template_repo.add_line(
            session=session,
            template_id=template_id,
            product_id=product_id,
            quantity=quantity,
            unit_price_override=unit_price_override,
            sort_order=sort_order,
            variant_ids=variant_ids,
        )

        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template_line.create",
            entity_type="quotation_template_line",
            actor_user_id=actor_id,
            entity_id=str(line.id),
            metadata={
                "template_id": str(template_id),
                "product_id": str(product_id),
                "quantity": quantity,
                "unit_price_override": str(unit_price_override) if unit_price_override else None,
            },
        )
        return line

    def update_template_line(
        self,
        session: Session,
        actor_id: UUID | None,
        line_id: UUID,
        quantity: int | None = None,
        unit_price_override: Decimal | None = None,
        clear_unit_price_override: bool = False,
        sort_order: int | None = None,
        variant_ids: list[UUID] | None = None,
    ) -> QuotationTemplateLine:
        line = self.template_repo.get_line_by_id(session, line_id)
        if not line:
            raise NotFoundError(f"Quotation template line '{line_id}' not found")

        template = self.template_repo.get_by_id(session, line.template_id)
        if not template:
            raise NotFoundError("Quotation template not found")

        if quantity is not None and quantity < template.plan.min_quantity:
            raise ValidationError(
                f"Line quantity ({quantity}) must be greater than or equal to plan's "
                f"min_quantity ({template.plan.min_quantity})"
            )

        if unit_price_override is not None and unit_price_override < Decimal("0.00"):
            raise ValidationError("unit_price_override cannot be negative")

        if variant_ids is not None:
            product = self.product_repo.get_by_id(session, line.product_id)
            if not product:
                raise NotFoundError("Product not found")
            product_variant_map = {v.id: v for v in product.variants}
            seen_attrs: set[str] = set()
            for v_id in variant_ids:
                if v_id not in product_variant_map:
                    raise ValidationError(
                        f"Variant '{v_id}' does not belong to product '{product.name}'"
                    )
                v = product_variant_map[v_id]
                if not v.is_active:
                    raise ValidationError(
                        f"Cannot add archived variant '{v.attribute}: {v.value}' to template"
                    )
                if v.attribute.lower() in seen_attrs:
                    raise ValidationError(
                        "At most one value per attribute allowed. Duplicate attribute: "
                        f"'{v.attribute}'"
                    )
                seen_attrs.add(v.attribute.lower())

        updated = self.template_repo.update_line(
            session=session,
            line=line,
            quantity=quantity,
            unit_price_override=unit_price_override,
            clear_unit_price_override=clear_unit_price_override,
            sort_order=sort_order,
            variant_ids=variant_ids,
        )

        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template_line.update",
            entity_type="quotation_template_line",
            actor_user_id=actor_id,
            entity_id=str(line.id),
            metadata={
                "quantity": updated.quantity,
                "unit_price_override": str(updated.unit_price_override)
                if updated.unit_price_override
                else None,
            },
        )
        return updated

    def delete_template_line(self, session: Session, actor_id: UUID | None, line_id: UUID) -> None:
        line = self.template_repo.get_line_by_id(session, line_id)
        if not line:
            raise NotFoundError(f"Quotation template line '{line_id}' not found")

        template_id = line.template_id
        self.template_repo.delete_line(session, line)

        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template_line.delete",
            entity_type="quotation_template_line",
            actor_user_id=actor_id,
            entity_id=str(line_id),
            metadata={"template_id": str(template_id)},
        )

    def reorder_template_lines(
        self,
        session: Session,
        actor_id: UUID | None,
        template_id: UUID,
        line_ids_in_order: list[UUID],
    ) -> list[QuotationTemplateLine]:
        template = self.template_repo.get_by_id(session, template_id)
        if not template:
            raise NotFoundError(f"Quotation template '{template_id}' not found")

        lines = self.template_repo.reorder_lines(session, template_id, line_ids_in_order)
        self.audit_repo.record(
            session=session,
            action="catalog.quotation_template.reorder_lines",
            entity_type="quotation_template",
            actor_user_id=actor_id,
            entity_id=str(template_id),
            metadata={"line_ids": [str(lid) for lid in line_ids_in_order]},
        )
        return lines

    # -------------------------------------------------------------------------
    # LOOKUPS
    # -------------------------------------------------------------------------

    def get_lookups(self, session: Session) -> CatalogLookupsResponse:
        products = self.product_repo.get_active_products(session)
        plans = self.plan_repo.get_active_plans(session)
        taxes = self.tax_repo.get_all_active_taxes(session)

        return CatalogLookupsResponse(
            products=[
                LookupProductItem(
                    id=p.id,
                    name=p.name,
                    type=p.type,
                    sales_price=p.sales_price,
                )
                for p in products
            ],
            plans=[
                LookupPlanItem(
                    id=pl.id,
                    name=pl.name,
                    price=pl.price,
                    billing_period=pl.billing_period,
                    min_quantity=pl.min_quantity,
                )
                for pl in plans
            ],
            taxes=[
                LookupTaxItem(
                    id=t.id,
                    name=t.name,
                    rate_percent=t.rate_percent,
                    price_included=t.price_included,
                    scope=t.scope,
                )
                for t in taxes
            ],
        )


catalog_service = CatalogService()
