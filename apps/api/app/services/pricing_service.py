from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationError
from app.domain.pricing.engine import price_order
from app.domain.pricing.models import (
    DiscountData,
    OrderLineInput,
    PlanData,
    ProductData,
    TaxData,
    VariantData,
)
from app.repositories import discount_repo, plan_repo, product_repo, tax_repo
from app.schemas.pricing import (
    PricedLineItemResponse,
    PricingPreviewRequest,
    PricingPreviewResponse,
    TaxBreakdownResponse,
)


class PricingService:
    def __init__(self) -> None:
        self.product_repo = product_repo
        self.tax_repo = tax_repo
        self.discount_repo = discount_repo
        self.plan_repo = plan_repo

    def preview_pricing(
        self, session: Session, req: PricingPreviewRequest
    ) -> PricingPreviewResponse:
        current_date = req.on_date or datetime.now(UTC).date()

        plan_data: PlanData | None = None
        if req.plan_id:
            plan = self.plan_repo.get_by_id(session, req.plan_id)
            if not plan:
                raise NotFoundError(f"Plan with id '{req.plan_id}' not found")
            plan_data = PlanData(
                id=str(plan.id),
                name=plan.name,
                price=plan.price,
                billing_period=plan.billing_period.value,
                min_quantity=plan.min_quantity,
            )

        # Load active taxes
        db_taxes = self.tax_repo.get_all_active_taxes(session)
        tax_data_list: list[TaxData] = []
        for t in db_taxes:
            specific_product_ids = tuple(str(p.id) for p in t.specific_products)
            product_types = tuple(t.product_types or [])
            tax_data_list.append(
                TaxData(
                    id=str(t.id),
                    name=t.name,
                    rate_percent=t.rate_percent,
                    price_included=t.price_included,
                    scope=t.scope.value,
                    product_types=product_types,
                    specific_product_ids=specific_product_ids,
                )
            )

        # Load active discounts
        db_discounts = self.discount_repo.get_all_active_discounts(session, on_date=current_date)
        discount_data_list: list[DiscountData] = []
        for d in db_discounts:
            product_ids = tuple(str(p.id) for p in d.products)
            discount_data_list.append(
                DiscountData(
                    id=str(d.id),
                    name=d.name,
                    type=d.type.value,
                    value=d.value,
                    min_purchase_amount=d.min_purchase_amount,
                    min_quantity=d.min_quantity,
                    start_date=d.start_date,
                    end_date=d.end_date,
                    usage_limit=d.usage_limit,
                    times_used=d.times_used,
                    applies_to=d.applies_to.value,
                    is_active=d.is_active,
                    product_ids=product_ids,
                )
            )

        # Build order line inputs
        order_lines: list[OrderLineInput] = []
        for idx, line_in in enumerate(req.lines):
            product = self.product_repo.get_by_id(session, line_in.product_id)
            if not product:
                raise NotFoundError(f"Line {idx + 1}: Product '{line_in.product_id}' not found")

            # Check variants belong to product
            selected_variants: list[VariantData] = []
            if line_in.variant_ids:
                product_variant_map = {v.id: v for v in product.variants}
                for v_id in line_in.variant_ids:
                    if v_id not in product_variant_map:
                        raise ValidationError(
                            f"Variant '{v_id}' does not belong to product '{product.name}'"
                        )
                    v = product_variant_map[v_id]
                    selected_variants.append(
                        VariantData(
                            id=str(v.id),
                            attribute=v.attribute,
                            value=v.value,
                            extra_price=v.extra_price,
                        )
                    )

            prod_data = ProductData(
                id=str(product.id),
                name=product.name,
                type=product.type.value,
                sales_price=product.sales_price,
            )

            order_lines.append(
                OrderLineInput(
                    product=prod_data,
                    quantity=line_in.quantity,
                    selected_variants=selected_variants,
                    unit_price_override=line_in.unit_price_override,
                )
            )

        # Call pure pricing engine
        result = price_order(
            lines=order_lines,
            plan=plan_data,
            discounts=discount_data_list,
            taxes=tax_data_list,
            on_date=current_date,
        )

        # Convert result to API response
        def map_line(line_item) -> PricedLineItemResponse:
            taxes_mapped = [
                TaxBreakdownResponse(
                    tax_id=t.tax_id,
                    name=t.name,
                    rate_percent=t.rate_percent,
                    price_included=t.price_included,
                    amount=t.amount,
                )
                for t in line_item.taxes
            ]
            return PricedLineItemResponse(
                product_id=line_item.product_id,
                product_name=line_item.product_name,
                product_type=line_item.product_type,
                unit_price=line_item.unit_price,
                quantity=line_item.quantity,
                subtotal=line_item.subtotal,
                applied_discount_id=line_item.applied_discount_id,
                applied_discount_name=line_item.applied_discount_name,
                discount_amount=line_item.discount_amount,
                taxable_net=line_item.taxable_net,
                taxes=taxes_mapped,
                tax_total=line_item.tax_total,
                gross=line_item.gross,
                is_plan_fee=line_item.is_plan_fee,
            )

        return PricingPreviewResponse(
            lines=[map_line(pline) for pline in result.lines],
            plan_line=map_line(result.plan_line) if result.plan_line else None,
            subtotal=result.subtotal,
            discount_total=result.discount_total,
            tax_total=result.tax_total,
            grand_total=result.grand_total,
            redeemable_discount_ids=result.redeemable_discount_ids,
        )


pricing_service = PricingService()
