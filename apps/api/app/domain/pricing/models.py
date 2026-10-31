"""
Plain dataclasses for the Brightloop Pricing Engine.
Zero database dependencies, zero I/O, completely decoupled for pure unit testing.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True)
class VariantData:
    id: str | UUID
    attribute: str
    value: str
    extra_price: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class ProductData:
    id: str | UUID
    name: str
    type: str  # software, add_on, service, goods
    sales_price: Decimal = Decimal("0.00")


@dataclass(frozen=True)
class TaxData:
    id: str | UUID
    name: str
    rate_percent: Decimal  # e.g. Decimal("18.00") for 18%
    price_included: bool = False
    scope: str = "all"  # all, product_types, specific_products
    product_types: tuple[str, ...] = field(default_factory=tuple)
    specific_product_ids: tuple[str | UUID, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class DiscountData:
    id: str | UUID
    name: str
    type: str  # fixed, percentage
    value: Decimal  # % (e.g. 10.00) or fixed amount (e.g. 500.00)
    min_purchase_amount: Decimal | None = None
    min_quantity: int | None = None
    start_date: date = date.min
    end_date: date = date.max
    usage_limit: int | None = None
    times_used: int = 0
    applies_to: str = "products"  # products, subscription
    is_active: bool = True
    product_ids: tuple[str | UUID, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class PlanData:
    id: str | UUID
    name: str
    price: Decimal = Decimal("0.00")  # Recurring fee
    billing_period: str = "monthly"  # daily, weekly, monthly, yearly
    min_quantity: int = 1


@dataclass
class OrderLineInput:
    product: ProductData
    quantity: int = 1
    selected_variants: list[VariantData] = field(default_factory=list)
    unit_price_override: Decimal | None = None


@dataclass
class TaxBreakdownItem:
    tax_id: str
    name: str
    rate_percent: Decimal
    price_included: bool
    amount: Decimal


@dataclass
class PricedLineItem:
    product_id: str
    product_name: str
    product_type: str
    unit_price: Decimal
    quantity: int
    subtotal: Decimal
    applied_discount_id: str | None = None
    applied_discount_name: str | None = None
    discount_amount: Decimal = Decimal("0.00")
    taxable_net: Decimal = Decimal("0.00")
    taxes: list[TaxBreakdownItem] = field(default_factory=list)
    tax_total: Decimal = Decimal("0.00")
    gross: Decimal = Decimal("0.00")
    is_plan_fee: bool = False


@dataclass
class OrderPricingResult:
    lines: list[PricedLineItem]
    plan_line: PricedLineItem | None
    subtotal: Decimal
    discount_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    redeemable_discount_ids: list[str] = field(default_factory=list)
