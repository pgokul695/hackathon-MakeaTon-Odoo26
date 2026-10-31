# ADR 0003: Deterministic Pricing Engine, Tax Resolution, and Discount Rules

## Status
Accepted

## Context
Brightloop Software requires a deterministic, highly auditable pricing engine to evaluate catalog items, dynamic variant selections, compound tax resolutions, multi-tier discounts, and quotation template lines. The engine must compute figures with exact financial correctness before subscriptions or invoices are generated.

Financial precision, strict avoidance of floating-point inaccuracies, deterministic tie-breaking, and transparent auditability are mandatory.

## Architectural Decisions

### 1. Pure Functional Architecture
- **Isolation**: The pricing engine is implemented in `app/domain/pricing/` as pure Python functions operating exclusively on immutable dataclasses. It has **zero database dependencies, zero ORM hooks, and zero network I/O**.
- **Reusability**: The exact same pure engine functions evaluate:
  - Dynamic quotation template previews (`POST /api/v1/pricing/preview`)
  - Live frontend quotation line changes
  - Recurring subscription renewals (Phase 3)
  - Invoice billing line item generations (Phase 4)

### 2. Monetary Precision and Rounding
- **Type Safety**: All prices, fees, and money amounts are represented exclusively using Python's `decimal.Decimal` (mapped to PostgreSQL `Numeric(12, 2)`). Floating point values (`float`) are banned.
- **Rounding Strategy**: Standard financial `ROUND_HALF_UP` to two decimal places (`Decimal("0.01")`).
- **Line-Level Application**: Rounding is applied per line item to tax and discount calculations. Order totals are strictly the arithmetic sum of rounded line amounts, ensuring:
  $$\text{Grand Total} = \sum \text{Line Gross} + \text{Plan Gross}$$
  $$\text{Total Tax} = \sum \text{Line Tax} + \text{Plan Tax}$$
  $$\text{Total Discount} = \sum \text{Line Discount}$$

### 3. Effective Unit Price & Variant Adjustments
- **Formula**:
  $$\text{Effective Unit Price} = (\text{Override} \text{ if provided, else } \text{Product Sales Price}) + \sum \text{Variant Extra Price}$$
- **One Value Per Attribute Rule**: An order line may select multiple variants (e.g. `Brand=Odoo`, `Color=Navy`), but at most **one** value per attribute name. Selecting multiple values for the same attribute raises a validation error.
- **Non-Negative Invariant**: While individual variant adjustments may be negative, the resulting effective unit price must stay non-negative ($\ge 0.00$).

### 4. Tax Resolution & Inclusive/Exclusive Taxes
- **Tax Scope Resolution**:
  - `all`: Applies to all products and to the recurring plan fee.
  - `product_types`: Applies to products matching the designated product type (`software`, `add_on`, `service`, `goods`).
  - `specific_products`: Applies exclusively to explicitly linked products via `product_taxes`.
  - `Plan Recurring Fee`: Subject strictly to `scope=all` taxes.
- **Inclusive Tax Base Extraction**:
  When a line contains price-included taxes with cumulative rate sum $S = \sum r_i$:
  $$\text{Taxable Base} = \frac{\text{Amount}}{1 + S}$$
  Each inclusive tax amount is rounded individually:
  $$\text{Tax}_i = \text{round}( \text{Taxable Base} \times r_i )$$
  $$\text{Taxable Net} = \text{Amount} - \sum \text{Tax}_i$$
- **Exclusive Tax Application**:
  Applied directly to the pre-tax taxable net:
  $$\text{Tax}_j = \text{round}( \text{Taxable Net} \times r_j )$$

### 5. Discount Rules, Scopes, and Best-Wins
- **Evaluation Base**: Discounts are evaluated strictly on the **pre-tax subtotal**. Taxes are computed on the discounted amount (discounts apply before tax).
- **Scope: Products**:
  - Evaluated per eligible line matching `discount_products`.
  - Thresholds: `min_quantity` compares to that line's quantity; `min_purchase_amount` compares to that line's pre-discount subtotal.
  - Value: Percentage of line subtotal, or fixed amount capped at line subtotal.
- **Scope: Subscription**:
  - Evaluated on the whole order after line-level discounts.
  - Thresholds: `min_quantity` compares to the sum of quantities across product lines; `min_purchase_amount` compares to order subtotal after line discounts.
  - Allocated proportionally across product lines so line taxes accurately reflect the post-discount base.
- **No Stacking**:
  - At most **one** products-scope discount per line.
  - At most **one** subscription-scope discount per order.
- **Deterministic Best-Wins Tie-Breaking**:
  When multiple discounts qualify, the winning discount is selected by:
  1. **Highest saving amount** (largest discount wins).
  2. **Earliest start date** (oldest promotion breaks ties).
  3. **Lowest ID** (alphabetical string sort for deterministic stability).
- **Plan Fee Exemption**: Discounts do **not** apply to recurring plan fees.

## Open Decisions & Future Work
- **Single Currency Assumption**: The platform defaults to `INR` (configured via `DEFAULT_CURRENCY`). Multi-currency conversion will be addressed in a future ADR.
- **Compound / Cascading Taxes**: All taxes currently apply concurrently to the taxable net base. Cascading/compound taxes (tax-on-tax) are deferred to a future ADR.
- **Discount Redemption**: In Phase 2, `price_order` reports `redeemable_discount_ids`. Atomic increment of `times_used` occurs in Phase 4 under PostgreSQL row locks during order confirmation.
