"""
Table-driven unit tests for the pure Brightloop Pricing Engine.
Zero database dependencies, zero I/O.
Tests every rule and edge case specified in Phase 2 Section 6.
"""

from datetime import date
from decimal import Decimal

import pytest

from app.domain.pricing import (
    DiscountData,
    OrderLineInput,
    PlanData,
    ProductData,
    TaxData,
    VariantData,
    apply_taxes,
    compute_unit_price,
    price_order,
    resolve_taxes,
    round_money,
)


def test_variant_extra_price_and_effective_unit_price():
    """Example from spec: Product 1000.00 + Brand=Odoo (+560.00) -> 1560.00."""
    prod = ProductData(
        id="prod-1",
        name="Enterprise ERP",
        type="software",
        sales_price=Decimal("1000.00"),
    )
    v1 = VariantData(
        id="var-1",
        attribute="Brand",
        value="Odoo",
        extra_price=Decimal("560.00"),
    )

    price = compute_unit_price(product=prod, selected_variants=[v1])
    assert price == Decimal("1560.00")

    # With price override
    price_override = compute_unit_price(
        product=prod,
        selected_variants=[v1],
        override=Decimal("1200.00"),
    )
    assert price_override == Decimal("1760.00")


def test_one_value_per_attribute_enforced():
    """At most ONE value per attribute is allowed; multiple values must raise ValueError."""
    prod = ProductData(id="p-1", name="ERP", type="software", sales_price=Decimal("100.00"))
    v1 = VariantData(id="v1", attribute="Brand", value="Odoo", extra_price=Decimal("50.00"))
    v2 = VariantData(id="v2", attribute="brand", value="SAP", extra_price=Decimal("100.00"))

    with pytest.raises(ValueError, match="multiple values selected for attribute 'brand'"):
        compute_unit_price(product=prod, selected_variants=[v1, v2])


def test_negative_effective_price_rejected():
    """Effective price cannot be negative, even if negative extra_price is allowed."""
    prod = ProductData(id="p-1", name="Basic Addon", type="add_on", sales_price=Decimal("50.00"))
    v_neg = VariantData(
        id="v-neg", attribute="DiscountTier", value="Extreme", extra_price=Decimal("-80.00")
    )

    with pytest.raises(ValueError, match="cannot be negative"):
        compute_unit_price(product=prod, selected_variants=[v_neg])


def test_exclusive_tax_calculation():
    """18% exclusive tax on 1000.00 -> Net 1000.00, Tax 180.00, Gross 1180.00."""
    gst18 = TaxData(id="tax-1", name="GST 18%", rate_percent=Decimal("18.00"), price_included=False)
    items, net, tax_tot, gross = apply_taxes(Decimal("1000.00"), [gst18])

    assert net == Decimal("1000.00")
    assert tax_tot == Decimal("180.00")
    assert gross == Decimal("1180.00")
    assert len(items) == 1
    assert items[0].amount == Decimal("180.00")


def test_inclusive_tax_extraction():
    """18% inclusive tax on 118.00 -> Base 100.00, Tax 18.00, Gross 118.00."""
    gst_inc = TaxData(
        id="tax-inc", name="GST 18% Inc", rate_percent=Decimal("18.00"), price_included=True
    )
    items, net, tax_tot, gross = apply_taxes(Decimal("118.00"), [gst_inc])

    assert net == Decimal("100.00")
    assert tax_tot == Decimal("18.00")
    assert gross == Decimal("118.00")
    assert items[0].amount == Decimal("18.00")


def test_mixed_inclusive_and_exclusive_taxes_on_same_line():
    """
    Test line with 10% inclusive tax and 5% exclusive tax on gross 110.00:
    Inclusive base = 110 / (1 + 0.10) = 100.00
    Inclusive tax = 10.00
    Taxable Net = 100.00
    Exclusive tax = 100.00 * 0.05 = 5.00
    Total tax = 15.00
    Gross = 100.00 + 15.00 = 115.00
    """
    tax_inc = TaxData(
        id="t-inc", name="Inc 10%", rate_percent=Decimal("10.00"), price_included=True
    )
    tax_exc = TaxData(id="t-exc", name="Exc 5%", rate_percent=Decimal("5.00"), price_included=False)

    items, net, tax_tot, gross = apply_taxes(Decimal("110.00"), [tax_inc, tax_exc])

    assert net == Decimal("100.00")
    assert tax_tot == Decimal("15.00")
    assert gross == Decimal("115.00")
    assert len(items) == 2
    assert items[0].amount == Decimal("10.00")
    assert items[1].amount == Decimal("5.00")


def test_tax_rounding_edge_cases():
    """
    ROUND_HALF_UP rounding tests:
    - 10.005 -> 10.01
    - 0.125 -> 0.13
    - 0.124 -> 0.12
    """
    assert round_money(Decimal("10.005")) == Decimal("10.01")
    assert round_money(Decimal("0.125")) == Decimal("0.13")
    assert round_money(Decimal("0.124")) == Decimal("0.12")
    assert round_money(Decimal("100.0049")) == Decimal("100.00")


def test_tax_resolution_by_scope():
    t_all = TaxData(id="t1", name="All", rate_percent=Decimal("18.00"), scope="all")
    t_types = TaxData(
        id="t2",
        name="Add-ons Only",
        rate_percent=Decimal("5.00"),
        scope="product_types",
        product_types=("add_on",),
    )
    t_spec = TaxData(
        id="t3",
        name="Special Software",
        rate_percent=Decimal("12.00"),
        scope="specific_products",
        specific_product_ids=("prod-xyz",),
    )
    all_taxes = [t_all, t_types, t_spec]

    # 1. Product with type add_on
    res_addon = resolve_taxes("add_on", "other-id", all_taxes)
    assert {t.id for t in res_addon} == {"t1", "t2"}

    # 2. Product matching specific product id
    res_spec = resolve_taxes("software", "prod-xyz", all_taxes)
    assert {t.id for t in res_spec} == {"t1", "t3"}

    # 3. Plan fee only resolves scope=all
    res_plan = resolve_taxes("software", "prod-xyz", all_taxes, is_plan_fee=True)
    assert [t.id for t in res_plan] == ["t1"]


def test_products_scope_percentage_and_fixed_discounts():
    """Percentage and fixed discounts applied per line on eligible products."""
    prod = ProductData(id="p1", name="SaaS", type="software", sales_price=Decimal("100.00"))
    disc_pct = DiscountData(
        id="d-pct",
        name="10% Off",
        type="percentage",
        value=Decimal("10.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    disc_fixed = DiscountData(
        id="d-fix",
        name="Flat 15 Off",
        type="fixed",
        value=Decimal("15.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )

    # Line of qty=1 subtotal=100.00:
    # 10% saving = 10.00, Flat 15 saving = 15.00 -> Flat 15 wins!
    res = price_order(
        lines=[OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[disc_pct, disc_fixed],
        taxes=[],
        on_date=date(2026, 6, 1),
    )
    assert res.subtotal == Decimal("100.00")
    assert res.discount_total == Decimal("15.00")
    assert res.grand_total == Decimal("85.00")
    assert res.lines[0].applied_discount_id == "d-fix"
    assert res.redeemable_discount_ids == ["d-fix"]


def test_fixed_discount_capped_at_eligible_subtotal():
    """Fixed discount of 150.00 on a 100.00 line cannot exceed 100.00."""
    prod = ProductData(id="p1", name="SaaS", type="software", sales_price=Decimal("100.00"))
    disc_fixed = DiscountData(
        id="d-huge",
        name="Flat 150 Off",
        type="fixed",
        value=Decimal("150.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )

    res = price_order(
        lines=[OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[disc_fixed],
        taxes=[],
        on_date=date(2026, 6, 1),
    )
    assert res.discount_total == Decimal("100.00")
    assert res.grand_total == Decimal("0.00")


def test_discount_threshold_boundaries_min_quantity_and_min_purchase():
    """Test boundary conditions: equal passes, one below fails for both scopes."""
    prod = ProductData(id="p1", name="SaaS", type="software", sales_price=Decimal("100.00"))
    disc_prod = DiscountData(
        id="d-min",
        name="Min 3 Qty, Min 300 Purchase",
        type="percentage",
        value=Decimal("10.00"),
        min_quantity=3,
        min_purchase_amount=Decimal("300.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )

    # Qty 2 -> Fails min_quantity=3
    res_fail_qty = price_order(
        lines=[OrderLineInput(product=prod, quantity=2)],
        plan=None,
        discounts=[disc_prod],
        taxes=[],
        on_date=date(2026, 6, 1),
    )
    assert res_fail_qty.discount_total == Decimal("0.00")

    # Qty 3 with price 100 -> Subtotal 300.00 -> Passes both (equal)
    res_pass = price_order(
        lines=[OrderLineInput(product=prod, quantity=3)],
        plan=None,
        discounts=[disc_prod],
        taxes=[],
        on_date=date(2026, 6, 1),
    )
    assert res_pass.discount_total == Decimal("30.00")

    # Qty 3 with price 90 (override) -> Subtotal 270.00 -> Fails min_purchase 300.00
    res_fail_amt = price_order(
        lines=[OrderLineInput(product=prod, quantity=3, unit_price_override=Decimal("90.00"))],
        plan=None,
        discounts=[disc_prod],
        taxes=[],
        on_date=date(2026, 6, 1),
    )
    assert res_fail_amt.discount_total == Decimal("0.00")


def test_discount_date_boundaries_inclusive_and_expired_exhausted():
    """Date window is inclusive on start_date and end_date; expired/exhausted are excluded."""
    prod = ProductData(id="p1", name="SaaS", type="software", sales_price=Decimal("100.00"))
    disc = DiscountData(
        id="d-date",
        name="10% Off",
        type="percentage",
        value=Decimal("10.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 31),
        usage_limit=5,
        times_used=4,
    )

    # 1. Day before start -> No discount
    res_before = price_order(
        [OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[disc],
        taxes=[],
        on_date=date(2026, 4, 30),
    )
    assert res_before.discount_total == Decimal("0.00")

    # 2. Exact start_date (inclusive) -> Applies
    res_start = price_order(
        [OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[disc],
        taxes=[],
        on_date=date(2026, 5, 1),
    )
    assert res_start.discount_total == Decimal("10.00")

    # 3. Exact end_date (inclusive) -> Applies
    res_end = price_order(
        [OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[disc],
        taxes=[],
        on_date=date(2026, 5, 31),
    )
    assert res_end.discount_total == Decimal("10.00")

    # 4. Day after end (expired) -> No discount
    res_after = price_order(
        [OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[disc],
        taxes=[],
        on_date=date(2026, 6, 1),
    )
    assert res_after.discount_total == Decimal("0.00")

    # 5. Exhausted discount (times_used >= usage_limit)
    exhausted_disc = DiscountData(
        id="d-exh",
        name="Exhausted",
        type="percentage",
        value=Decimal("10.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 31),
        usage_limit=5,
        times_used=5,
    )
    res_exh = price_order(
        [OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[exhausted_disc],
        taxes=[],
        on_date=date(2026, 5, 15),
    )
    assert res_exh.discount_total == Decimal("0.00")


def test_discount_best_wins_and_tie_breaker():
    """
    Tie-breaking:
    1. Highest saving
    2. Earliest start_date
    3. Lowest id
    """
    prod = ProductData(id="p1", name="SaaS", type="software", sales_price=Decimal("100.00"))

    # Two discounts with exact same saving of 10.00, but d-early started earlier
    d_early = DiscountData(
        id="d-b",
        name="Early Discount",
        type="percentage",
        value=Decimal("10.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    d_late = DiscountData(
        id="d-a",
        name="Late Discount",
        type="percentage",
        value=Decimal("10.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 2, 1),
        end_date=date(2026, 12, 31),
    )

    res = price_order(
        [OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[d_late, d_early],
        taxes=[],
        on_date=date(2026, 6, 1),
    )
    assert res.lines[0].applied_discount_id == "d-b"


def test_discount_applied_before_tax():
    """
    Spec requirement: Discounts apply BEFORE tax, so tax is computed on the discounted amount.
    Line: 100.00, 10% discount = 10.00 -> Net 90.00.
    18% tax on 90.00 = 16.20.
    Gross = 90.00 + 16.20 = 106.20.
    """
    prod = ProductData(id="p1", name="SaaS", type="software", sales_price=Decimal("100.00"))
    disc = DiscountData(
        id="d1",
        name="10% Off",
        type="percentage",
        value=Decimal("10.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    gst = TaxData(id="t1", name="GST 18%", rate_percent=Decimal("18.00"), scope="all")

    res = price_order(
        [OrderLineInput(product=prod, quantity=1)],
        plan=None,
        discounts=[disc],
        taxes=[gst],
        on_date=date(2026, 6, 1),
    )
    assert res.subtotal == Decimal("100.00")
    assert res.discount_total == Decimal("10.00")
    assert res.lines[0].taxable_net == Decimal("90.00")
    assert res.lines[0].tax_total == Decimal("16.20")
    assert res.grand_total == Decimal("106.20")


def test_plan_fee_taxed_but_not_discounted():
    """
    Plan recurring fee is invoiced as its own line:
    - Taxed by scope=all taxes
    - Discounts do NOT apply to plan fee
    """
    plan = PlanData(id="plan-1", name="Gold Plan", price=Decimal("500.00"))
    disc_sub = DiscountData(
        id="d-sub",
        name="20% Off Sub",
        type="percentage",
        value=Decimal("20.00"),
        applies_to="subscription",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    gst = TaxData(id="t1", name="GST 18%", rate_percent=Decimal("18.00"), scope="all")

    # Order with no product lines, only plan fee
    res = price_order(
        lines=[],
        plan=plan,
        discounts=[disc_sub],
        taxes=[gst],
        on_date=date(2026, 6, 1),
    )
    assert res.subtotal == Decimal("500.00")
    assert res.discount_total == Decimal("0.00")  # Plan fee is NOT discounted
    assert res.plan_line is not None
    assert res.plan_line.tax_total == Decimal("90.00")  # 18% of 500
    assert res.grand_total == Decimal("590.00")


def test_totals_equal_sum_of_rounded_lines():
    """
    Comprehensive multi-line order test verifying that order totals
    strictly equal the sum of rounded line values.
    """
    p1 = ProductData(id="p1", name="CRM", type="software", sales_price=Decimal("1000.00"))
    p2 = ProductData(id="p2", name="Analytics", type="add_on", sales_price=Decimal("250.00"))
    v_sap = VariantData(id="v1", attribute="Brand", value="SAP", extra_price=Decimal("900.00"))

    plan = PlanData(id="plan-m", name="Monthly Pro", price=Decimal("200.00"))

    disc_p1 = DiscountData(
        id="d-crm",
        name="5% CRM",
        type="percentage",
        value=Decimal("5.00"),
        applies_to="products",
        product_ids=("p1",),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    tax_all = TaxData(id="t-all", name="GST 18%", rate_percent=Decimal("18.00"), scope="all")
    tax_addon = TaxData(
        id="t-addon",
        name="Addon Cess 2%",
        rate_percent=Decimal("2.00"),
        scope="product_types",
        product_types=("add_on",),
    )

    lines = [
        OrderLineInput(
            product=p1, quantity=2, selected_variants=[v_sap]
        ),  # Unit = 1900.00, sub = 3800.00
        OrderLineInput(product=p2, quantity=4),  # Unit = 250.00, sub = 1000.00
    ]

    res = price_order(
        lines=lines,
        plan=plan,
        discounts=[disc_p1],
        taxes=[tax_all, tax_addon],
        on_date=date(2026, 6, 1),
    )

    # Line 1:
    # Subtotal: 3800.00. 5% discount = 190.00. Net: 3610.00.
    # Tax: 18% of 3610.00 = 649.80. Gross: 4259.80.
    l1 = res.lines[0]
    assert l1.subtotal == Decimal("3800.00")
    assert l1.discount_amount == Decimal("190.00")
    assert l1.taxable_net == Decimal("3610.00")
    assert l1.tax_total == Decimal("649.80")
    assert l1.gross == Decimal("4259.80")

    # Line 2:
    # Subtotal: 1000.00. Discount: 0.00. Net: 1000.00.
    # Taxes: 18% all (180.00) + 2% addon (20.00) = 200.00. Gross: 1200.00.
    l2 = res.lines[1]
    assert l2.subtotal == Decimal("1000.00")
    assert l2.discount_amount == Decimal("0.00")
    assert l2.taxable_net == Decimal("1000.00")
    assert l2.tax_total == Decimal("200.00")
    assert l2.gross == Decimal("1200.00")

    # Plan Line:
    # Subtotal: 200.00. Discount: 0.00. Net: 200.00.
    # Taxes: 18% all (36.00). Gross: 236.00.
    assert res.plan_line is not None
    assert res.plan_line.subtotal == Decimal("200.00")
    assert res.plan_line.tax_total == Decimal("36.00")
    assert res.plan_line.gross == Decimal("236.00")

    # Verify order totals are exact sum of lines + plan
    assert res.subtotal == l1.subtotal + l2.subtotal + res.plan_line.subtotal
    assert res.discount_total == l1.discount_amount + l2.discount_amount
    assert res.tax_total == l1.tax_total + l2.tax_total + res.plan_line.tax_total
    assert res.grand_total == l1.gross + l2.gross + res.plan_line.gross
