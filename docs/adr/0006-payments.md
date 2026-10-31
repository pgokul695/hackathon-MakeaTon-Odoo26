# ADR 0006: Payments, Stripe Integration, and Review Queue

## Status
Accepted

## Context
Brightloop needs support for multiple payment methods (manual bank transfers, cash, checks, and Stripe test mode cards), overpayment prevention, idempotent webhook processing, reusable payment links, and payment reconciliation reviews.

## Decisions

1. **Multi-Method Payments**:
   - Supported payment methods: `stripe`, `bank_transfer`, `cash`, `check`, `custom`.
   - Recording a payment executes under a database transaction with a row lock (`FOR UPDATE`) on the invoice.
   - Payments update `amount_paid` and `amount_due`. When `amount_due <= 0`, invoice status transitions to `PAID`.

2. **Strict Overpayment Protection**:
   - Attempting to record a payment where `amount > amount_due` raises a validation error (`PAYMENT_EXCEEDS_BALANCE`) preventing ledger anomalies.
   - The UI displays live remaining balance badges and rejects excess amounts before submission.

3. **Stripe Test Mode Integration**:
   - Self-service payment links are created via Stripe `Price` and `PaymentLink` APIs in test mode.
   - The system reuses active links matching the outstanding balance to prevent duplicate checkout sessions.
   - CLI tool `python -m app.cli stripe-simulate-payment <invoice_id>` simulates checkout completion without requiring live external webhooks.

4. **Webhook Idempotency & Review Queue**:
   - Incoming webhook events are recorded in `stripe_events` keyed by event ID (`evt_...`). If already processed, subsequent deliveries are acknowledged as 200 OK without re-executing.
   - If an event arrives for an invoice already paid or with mismatched amounts, an entry is created in `payment_reviews` (`needs_review`) for admin triage.
   - Staff can resolve reviews (`applied`, `refunded`, `ignored`) with audit logging.

5. **Payment Voiding**:
   - Only Admins and Finance managers can void a payment.
   - Voiding subtracts the payment amount from `amount_paid`, resets `amount_due`, reverts invoice status from `PAID` back to `CONFIRMED`, and logs an audit entry with a mandatory reason.

## Consequences
- Accurate accounting with multi-method reconciliation.
- Resilient Stripe integration that handles retries, idempotency, and edge-case exceptions gracefully.
