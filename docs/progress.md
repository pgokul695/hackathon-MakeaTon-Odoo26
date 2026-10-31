# Brightloop Project Progress Checkpoints

## Workstream A: Payments, Stripe Payment Links, Receipts
- Status: DONE (P0 complete)
- Shipped: `payments`, `payment_links`, `stripe_events`, `payment_reviews` tables; payment recording with row locking, atomic amount_due updates, status flip to Paid at 0 due; admin-only voiding; Stripe test-mode link generation, deactivation, and webhook handling with signature verification; `stripe-simulate-payment` CLI; receipt and link email templates enqueued via outbox.
- Tests: `apps/api/tests/test_payments_and_stripe.py` (9/9 passed).
- Not Done: None.
- Deviations: None.

## Workstream B: Customer Portal
- Status: DONE (P0 complete)
- Shipped: Customer self-service portal APIs (`/portal/summary`, `/me/subscriptions/{id}/*`, `/me/invoices/*`, `/me/payments`, `/me/profile`); owner-scoped 404 security across all portal endpoints; draft invoices strictly hidden from portal; self-service quotation acceptance, pause, resume, close, renew gated by plan capability flags and state machine; customer pay-now payment link generation; customer profile editing.
- Tests: `apps/api/tests/test_customer_portal.py` (4/4 passed).
- Not Done: None.
- Deviations: None.

## Workstream C: Finance Dashboard & Reminders
- Status: DONE (P0 complete)
- Shipped: Server-side aggregate endpoints under `/dashboard/*` (active subscriptions, normalized MRR/ARR, revenue collected, billed, outstanding, overdue, collection rate, 1-30/31-60/61-90/90+ ageing buckets, plan mix, top customers, upcoming renewals, overdue invoices table); `daily_metrics` snapshot table with idempotent `backfill-metrics` CLI; automated overdue reminder worker job with 1, 7, 14 days offsets and `reminder_log` deduplication; manual staff reminder with daily rate limiting.
- Tests: `apps/api/tests/test_dashboard_and_reminders.py` (6/6 passed).
- Not Done: None.
- Deviations: None.

## Workstream D: Hardening, Performance Proof & Delivery
- Status: DONE (P0 complete)
- Shipped: Comprehensive security headers on FastAPI and Next.js (nosniff, frameguard, CSP, referrer policy, permissions policy); automated latency benchmark `make perf` verifying p95 < 2s across critical endpoints (p95 ~4-141ms achieved); ADRs 0005 through 0008; production operational runbook `docs/runbook.md`, security policy `docs/security.md`, and screen share demo script `docs/demo-script.md`; complete frontend TypeScript build with zero compilation errors.
- Tests: All 209 backend pytest tests passed; Next.js 37 routes built and type-checked; `make perf` benchmark passed.
- Not Done: None.
- Deviations: None.
