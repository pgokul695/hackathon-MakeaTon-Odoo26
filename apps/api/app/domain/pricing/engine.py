"""
Pure, deterministic pricing engine for Brightloop Subscription Platform.
Implements:
- compute_unit_price with variant adjustments and one-value-per-attribute validation.
- resolve_taxes based on tax scope (all, product_types, specific_products, plan fee).
- apply_taxes supporting inclusive, exclusive, and mixed taxes with ROUND_HALF_UP.
- Pre-tax discount evaluation with no stacking, best-wins, tie-breakers, and boundaries.
- price_order combining product lines, plan fee line, and order totals.
"""

from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from app.domain.pricing.models import (
    DiscountData,
    OrderLineInput,
    OrderPricingResult,
    PlanData,
    PricedLineItem,
    ProductData,
    TaxBreakdownItem,
    TaxData,
    VariantData,
)

TWO_PLACES = Decimal("0.01")


def round_money(value: Decimal) -> Decimal:
    """Rounds a Decimal monetary value using ROUND_HALF_UP to two decimal places."""
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def compute_unit_price(
    product: ProductData,
    selected_variants: list[VariantData],
    override: Decimal | None = None,
) -> Decimal:
    """
    Computes effective unit price:
      effective_price = (override or product.sales_price) + sum(v.extra_price)

    Validates:
      - At most ONE value per attribute across selected_variants.
      - Resulting unit price must be non-negative (>= 0).
    """
    seen_attributes: set[str] = set()
    for variant in selected_variants:
        attr_norm = variant.attribute.strip().lower()
        if attr_norm in seen_attributes:
            msg = (
                f"Invalid variant selection: multiple values selected for "
                f"attribute '{variant.attribute}'"
            )
            raise ValueError(msg)
        seen_attributes.add(attr_norm)

    base = override if override is not None else product.sales_price
    extra = sum((v.extra_price for v in selected_variants), Decimal("0.00"))
    effective = base + extra

    if effective < Decimal("0.00"):
        raise ValueError(f"Effective unit price cannot be negative: {effective:.2f}")

    return round_money(effective)


def resolve_taxes(
    product_type: str,
    product_id: str | None,
    all_taxes: list[TaxData],
    is_plan_fee: bool = False,
) -> list[TaxData]:
    """
    Resolves active taxes applicable to a product line or recurring plan fee.
    Resolution rules:
      - For plan fee: only taxes where scope == 'all'.
      - For products:
          1. scope == 'all'
          2. scope == 'product_types' and product.type in tax.product_types
          3. scope == 'specific_products' and product.id in tax.specific_product_ids
    """
    resolved: list[TaxData] = []
    prod_type_norm = product_type.strip().lower()
    prod_id_str = str(product_id) if product_id else ""

    for tax in all_taxes:
        if is_plan_fee:
            if tax.scope == "all":
                resolved.append(tax)
            continue

        if tax.scope == "all":
            resolved.append(tax)
        elif tax.scope == "product_types":
            types_norm = [t.strip().lower() for t in tax.product_types]
            if prod_type_norm in types_norm:
                resolved.append(tax)
        elif tax.scope == "specific_products":
            ids_norm = [str(pid) for pid in tax.specific_product_ids]
            if prod_id_str and prod_id_str in ids_norm:
                resolved.append(tax)

    return resolved


def apply_taxes(
    amount: Decimal,
    taxes: list[TaxData],
) -> tuple[list[TaxBreakdownItem], Decimal, Decimal, Decimal]:
    """
    Calculates tax amounts for a given net or gross amount.
    Supports price_included (inclusive) and exclusive taxes on the same line.

    For inclusive taxes:
      S = sum(inclusive_rates)
      base = amount / (1 + S)
      each inclusive tax = round_money(base * rate)
      taxable_net = amount - sum(inclusive_tax_amounts)
    For exclusive taxes:
      each exclusive tax = round_money(taxable_net * rate)

    Returns:
      (tax_breakdown_items, taxable_net, line_tax_total, line_gross)
    """
    if amount <= Decimal("0.00") or not taxes:
        return [], round_money(amount), Decimal("0.00"), round_money(amount)

    inclusive_taxes = [t for t in taxes if t.price_included]
    exclusive_taxes = [t for t in taxes if not t.price_included]

    tax_items: list[TaxBreakdownItem] = []

    if inclusive_taxes:
        sum_rates = sum(
            (t.rate_percent / Decimal("100") for t in inclusive_taxes),
            Decimal("0.00"),
        )
        base = amount / (Decimal("1") + sum_rates)

        for tax in inclusive_taxes:
            rate_dec = tax.rate_percent / Decimal("100")
            tax_amt = round_money(base * rate_dec)
            tax_items.append(
                TaxBreakdownItem(
                    tax_id=str(tax.id),
                    name=tax.name,
                    rate_percent=tax.rate_percent,
                    price_included=True,
                    amount=tax_amt,
                )
            )

        inclusive_tax_sum = sum((item.amount for item in tax_items), Decimal("0.00"))
        taxable_net = round_money(amount - inclusive_tax_sum)
    else:
        taxable_net = round_money(amount)

    for tax in exclusive_taxes:
        rate_dec = tax.rate_percent / Decimal("100")
        tax_amt = round_money(taxable_net * rate_dec)
        tax_items.append(
            TaxBreakdownItem(
                tax_id=str(tax.id),
                name=tax.name,
                rate_percent=tax.rate_percent,
                price_included=False,
                amount=tax_amt,
            )
        )

    line_tax_total = sum((item.amount for item in tax_items), Decimal("0.00"))
    line_gross = round_money(taxable_net + line_tax_total)

    return tax_items, taxable_net, line_tax_total, line_gross


def is_discount_eligible(discount: DiscountData, on_date: date) -> bool:
    """Validates active state, date window (inclusive), and usage exhaustion."""
    if not discount.is_active:
        return False
    if on_date < discount.start_date or on_date > discount.end_date:
        return False
    return not (discount.usage_limit is not None and discount.times_used >= discount.usage_limit)


def evaluate_line_discount(
    product_id: str | None,
    quantity: int,
    subtotal: Decimal,
    discounts: list[DiscountData],
    on_date: date,
) -> tuple[DiscountData | None, Decimal]:
    """
    Evaluates best discount for a products-scope line.
    No stacking: at most ONE products-scope discount per line.
    Best wins (highest savings; tie-break: earliest start_date, then lowest id).
    """
    prod_id_str = str(product_id) if product_id else ""
    candidates: list[tuple[Decimal, DiscountData]] = []

    for d in discounts:
        if d.applies_to != "products":
            continue
        if not is_discount_eligible(d, on_date):
            continue

        # Check discount_products link
        prod_ids = [str(pid) for pid in d.product_ids]
        if prod_id_str not in prod_ids:
            continue

        # Check line-level thresholds
        if d.min_quantity is not None and quantity < d.min_quantity:
            continue
        if d.min_purchase_amount is not None and subtotal < d.min_purchase_amount:
            continue

        # Compute saving
        if d.type == "percentage":
            saving = round_money(subtotal * (d.value / Decimal("100")))
        elif d.type == "fixed":
            saving = min(round_money(d.value), subtotal)
        else:
            continue

        if saving > Decimal("0.00"):
            candidates.append((saving, d))

    if not candidates:
        return None, Decimal("0.00")

    # Tie-breaking: largest saving wins; earliest start_date; lowest id
    candidates.sort(key=lambda item: (-item[0], item[1].start_date, str(item[1].id)))
    best_saving, best_discount = candidates[0]
    return best_discount, best_saving


def evaluate_subscription_discount(
    total_quantity: int,
    order_subtotal_after_line_discounts: Decimal,
    discounts: list[DiscountData],
    on_date: date,
) -> tuple[DiscountData | None, Decimal]:
    """
    Evaluates best discount for a subscription-scope order.
    Min quantity compares to total quantity across all product lines.
    Min purchase compares to order subtotal after line discounts.
    """
    if order_subtotal_after_line_discounts <= Decimal("0.00"):
        return None, Decimal("0.00")

    candidates: list[tuple[Decimal, DiscountData]] = []

    for d in discounts:
        if d.applies_to != "subscription":
            continue
        if not is_discount_eligible(d, on_date):
            continue

        # Check order-level thresholds
        if d.min_quantity is not None and total_quantity < d.min_quantity:
            continue
        if (
            d.min_purchase_amount is not None
            and order_subtotal_after_line_discounts < d.min_purchase_amount
        ):
            continue

        # Compute saving
        if d.type == "percentage":
            saving = round_money(order_subtotal_after_line_discounts * (d.value / Decimal("100")))
        elif d.type == "fixed":
            saving = min(round_money(d.value), order_subtotal_after_line_discounts)
        else:
            continue

        if saving > Decimal("0.00"):
            candidates.append((saving, d))

    if not candidates:
        return None, Decimal("0.00")

    candidates.sort(key=lambda item: (-item[0], item[1].start_date, str(item[1].id)))
    best_saving, best_discount = candidates[0]
    return best_discount, best_saving


def price_order(
    lines: list[OrderLineInput],
    plan: PlanData | None,
    discounts: list[DiscountData],
    taxes: list[TaxData],
    on_date: date | None = None,
) -> OrderPricingResult:
    """
    Performs full deterministic order pricing.
    Discounts apply BEFORE tax.
    Plan fee is taxed by scope=all taxes; discounts do NOT apply to plan fee.
    """
    eval_date = on_date or datetime.now(UTC).date()
    redeemable_discount_ids: list[str] = []

    # Step 1: Compute unit prices, line subtotals, and line-level product discounts
    intermediate_lines: list[dict] = []
    total_product_quantity = 0

    for line_in in lines:
        u_price = compute_unit_price(
            product=line_in.product,
            selected_variants=line_in.selected_variants,
            override=line_in.unit_price_override,
        )
        line_sub = round_money(u_price * line_in.quantity)
        total_product_quantity += line_in.quantity

        p_disc, p_disc_amt = evaluate_line_discount(
            product_id=str(line_in.product.id),
            quantity=line_in.quantity,
            subtotal=line_sub,
            discounts=discounts,
            on_date=eval_date,
        )

        after_p_disc = line_sub - p_disc_amt
        if p_disc and p_disc_amt > Decimal("0.00"):
            d_id = str(p_disc.id)
            if d_id not in redeemable_discount_ids:
                redeemable_discount_ids.append(d_id)

        intermediate_lines.append(
            {
                "input": line_in,
                "unit_price": u_price,
                "subtotal": line_sub,
                "product_discount": p_disc,
                "product_discount_amount": p_disc_amt,
                "post_product_discount": after_p_disc,
                "subscription_discount_share": Decimal("0.00"),
            }
        )

    # Step 2: Evaluate subscription-level discount on order subtotal after line discounts
    subtotal_after_line_discounts = sum(
        (item["post_product_discount"] for item in intermediate_lines),
        Decimal("0.00"),
    )

    sub_disc, sub_disc_amt = evaluate_subscription_discount(
        total_quantity=total_product_quantity,
        order_subtotal_after_line_discounts=subtotal_after_line_discounts,
        discounts=discounts,
        on_date=eval_date,
    )

    if sub_disc and sub_disc_amt > Decimal("0.00"):
        s_id = str(sub_disc.id)
        if s_id not in redeemable_discount_ids:
            redeemable_discount_ids.append(s_id)

        # Allocate subscription discount proportionally across product lines
        if subtotal_after_line_discounts > Decimal("0.00"):
            allocated_so_far = Decimal("0.00")
            for idx, item in enumerate(intermediate_lines):
                if idx == len(intermediate_lines) - 1:
                    # Last line absorbs remainder to prevent 1-cent rounding drift
                    item["subscription_discount_share"] = sub_disc_amt - allocated_so_far
                else:
                    share = round_money(
                        sub_disc_amt
                        * (item["post_product_discount"] / subtotal_after_line_discounts)
                    )
                    item["subscription_discount_share"] = share
                    allocated_so_far += share

    # Step 3: Compute taxes and build final PricedLineItems
    priced_lines: list[PricedLineItem] = []

    for item in intermediate_lines:
        line_in: OrderLineInput = item["input"]
        total_line_disc = item["product_discount_amount"] + item["subscription_discount_share"]
        taxable_base = max(Decimal("0.00"), item["subtotal"] - total_line_disc)

        # Resolve taxes for product
        line_taxes = resolve_taxes(
            product_type=line_in.product.type,
            product_id=line_in.product.id,
            all_taxes=taxes,
            is_plan_fee=False,
        )

        tax_breakdown, line_net, line_tax_tot, line_gross = apply_taxes(
            amount=taxable_base,
            taxes=line_taxes,
        )

        applied_id = None
        applied_name = None
        if item["product_discount"]:
            applied_id = str(item["product_discount"].id)
            applied_name = item["product_discount"].name
        elif sub_disc:
            applied_id = str(sub_disc.id)
            applied_name = sub_disc.name

        priced_lines.append(
            PricedLineItem(
                product_id=str(line_in.product.id),
                product_name=line_in.product.name,
                product_type=line_in.product.type,
                unit_price=item["unit_price"],
                quantity=line_in.quantity,
                subtotal=item["subtotal"],
                applied_discount_id=applied_id,
                applied_discount_name=applied_name,
                discount_amount=total_line_disc,
                taxable_net=line_net,
                taxes=tax_breakdown,
                tax_total=line_tax_tot,
                gross=line_gross,
                is_plan_fee=False,
            )
        )

    # Step 4: Plan recurring fee line
    plan_line: PricedLineItem | None = None
    if plan is not None:
        fee_price = round_money(plan.price)
        plan_taxes = resolve_taxes(
            product_type="",
            product_id=None,
            all_taxes=taxes,
            is_plan_fee=True,
        )
        tax_breakdown, plan_net, plan_tax_tot, plan_gross = apply_taxes(
            amount=fee_price,
            taxes=plan_taxes,
        )

        plan_line = PricedLineItem(
            product_id=str(plan.id),
            product_name=f"Plan Fee: {plan.name}",
            product_type="plan_fee",
            unit_price=fee_price,
            quantity=1,
            subtotal=fee_price,
            applied_discount_id=None,
            applied_discount_name=None,
            discount_amount=Decimal("0.00"),
            taxable_net=plan_net,
            taxes=tax_breakdown,
            tax_total=plan_tax_tot,
            gross=plan_gross,
            is_plan_fee=True,
        )

    # Step 5: Calculate Order Totals
    # Subtotal is sum of line subtotals + plan fee subtotal
    subtotal = sum((line_item.subtotal for line_item in priced_lines), Decimal("0.00"))
    if plan_line:
        subtotal += plan_line.subtotal

    discount_total = sum(
        (line_item.discount_amount for line_item in priced_lines),
        Decimal("0.00"),
    )

    tax_total = sum((line_item.tax_total for line_item in priced_lines), Decimal("0.00"))
    if plan_line:
        tax_total += plan_line.tax_total

    grand_total = sum((line_item.gross for line_item in priced_lines), Decimal("0.00"))
    if plan_line:
        grand_total += plan_line.gross

    return OrderPricingResult(
        lines=priced_lines,
        plan_line=plan_line,
        subtotal=round_money(subtotal),
        discount_total=round_money(discount_total),
        tax_total=round_money(tax_total),
        grand_total=round_money(grand_total),
        redeemable_discount_ids=redeemable_discount_ids,
    )
