# ADR 0007: Finance Dashboard, Metric Rollups & Automated Reminders

## Status
Accepted

## Context
Finance operations require real-time visibility into Monthly Recurring Revenue (MRR), collection velocity, cash flow by payment instrument, accounts receivable ageing, and overdue follow-ups. High transaction volume demands fast queries (p95 < 2s) without table scans.

## Decisions

1. **Daily Metric Snapshots (`daily_metrics`)**:
   - Aggregated metrics (billed volume, collected volume, net collections, new MRR, churned MRR, active subscriber count) are computed daily and cached in `daily_metrics`.
   - The billing worker runs an idempotent backfill job (`backfill_daily_metrics`) to precalculate timeseries points.
   - Real-time endpoints query `daily_metrics` for historical windows and supplement with today's live ledger delta.

2. **Accounts Receivable Ageing Buckets**:
   - Invoices are categorized into standardized ageing buckets: `Current` (0 days), `1-30 days`, `31-60 days`, `61-90 days`, and `90+ days` based on `(today - due_date)`.
   - Buckets power interactive visual bar charts and alert finance teams to delinquent accounts.

3. **Rate-Limited Dunning & Reminders (`reminder_logs`)**:
   - Automated reminder schedules trigger at 1, 7, and 14 days overdue.
   - All dispatches are recorded in `reminder_logs` with `(invoice_id, scheduled_date)` constraints preventing multiple emails for the same trigger.
   - Manual reminder dispatches via the staff UI enforce a 1-per-calendar-day rate limit (returning HTTP 429 upon premature repeat).

4. **Owner-Scoping & Security**:
   - Staff report endpoints require `report:read` permission.
   - Customer portal endpoints strictly scope queries to `current_user.customer_id`, returning 404 for foreign IDs.

## Consequences
- Fast dashboard response times (< 150ms p95 verified by `make perf`).
- Controlled dunning communications preventing spam while maximizing collections.
