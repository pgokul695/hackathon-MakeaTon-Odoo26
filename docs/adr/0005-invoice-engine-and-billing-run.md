# ADR 0005: Invoice Engine, Automated Billing Run & PDF Generation

## Status
Accepted

## Context
Brightloop requires automated invoice generation from active subscriptions, recurring scheduled billing runs, immutable invoice lifecycle progression (Draft -> Confirmed -> Paid), deterministic taxes and discounts calculation, and WeasyPrint-generated PDF tax invoices.

## Decisions

1. **State Machine & Row Locking**:
   - Invoices follow strict lifecycle transitions: `Draft` -> `Confirmed` -> `Paid`, with `Cancelled` permitted from Draft or Confirmed (when no confirmed payments exist).
   - All state transitions acquire a `FOR UPDATE` row lock on the invoice to eliminate race conditions between worker tasks and staff actions.

2. **Idempotent Billing Run**:
   - The billing worker runs daily and queries active subscriptions where `next_billing_date <= today`.
   - Each invoice generation verifies that no invoice already exists for that subscription period.
   - Upon invoice confirmation, the subscription's `next_billing_date` advances forward by its billing period (e.g. 1 month or 1 year) using business-local dates (`Asia/Kolkata`) via the injectable `Clock`.

3. **Deterministic Tax & Discount Application**:
   - Taxes (GST) and tiered volume discounts are computed using `Decimal` arithmetic.
   - Invoices store snapshot values (`subtotal`, `tax_amount`, `discount_amount`, `grand_total`, `amount_paid`, `amount_due`) preventing historical shifts when catalog prices change.

4. **PDF Engine**:
   - WeasyPrint compiles Jinja2 HTML templates into professional PDF tax invoices compliant with Indian GST formatting.
   - PDFs are served inline or attached to notification emails.

## Consequences
- Guaranteed zero double-billing due to period uniqueness constraints.
- Financial integrity preserved with immutable invoice line items and audit logging.
