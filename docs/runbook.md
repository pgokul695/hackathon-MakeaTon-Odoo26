# Brightloop Operational Runbook

This guide covers operational administration, incident response, daily billing routines, email troubleshooting, and Stripe webhook maintenance for the Brightloop Subscription Platform.

---

## 1. Quickstart & Service Management

### Starting Services
```bash
# Start all containers in the background
docker compose up -d

# Check status of all containers
docker compose ps
```

### Checking Container Health & Logs
```bash
# View aggregated live logs
docker compose logs -f

# Specific service logs
docker compose logs -f api
docker compose logs -f worker
docker compose logs -f web
```

---

## 2. Database Migrations & Seeding

### Running Database Migrations
```bash
make migrate
```

### Seeding Initial Data
```bash
# Seed standard demo customers, plans, products, taxes, and subscriptions
PYTHONPATH=apps/api apps/api/.venv/bin/python -m app.cli seed-demo

# Seed bulk history for analytics & timeseries demonstrations
PYTHONPATH=apps/api apps/api/.venv/bin/python -m app.cli seed-bulk
```

### Creating Staff Administrators
```bash
PYTHONPATH=apps/api apps/api/.venv/bin/python -m app.cli create-admin \
  --email "admin@brightloop.software" \
  --password "BrightloopAdmin@2026!" \
  --name "System Administrator"
```

---

## 3. Worker Tasks & Automated Billing Run

The Brightloop worker (`brightloop-worker`) continuously processes background queues and executes scheduled jobs:
1. **Billing Run**: Generates draft invoices for active subscriptions whose `next_billing_date <= today`, confirms them, and advances the subscription billing cycle.
2. **Email Outbox Processor**: Dispatches queued emails through Resend API with exponential backoff on retries.
3. **Daily Metrics Rollup**: Precalculates revenue, collections, and subscriber retention metrics for dashboard analytics.

### Triggering Manual Billing Run
```bash
PYTHONPATH=apps/api apps/api/.venv/bin/python -c "
from app.db.session import SessionLocal
from app.services.invoicing_service import invoicing_service
from app.core.clock import system_clock
with SessionLocal() as session:
    result = invoicing_service.run_billing_cycle(session, clock=system_clock)
    print('Billing run completed:', result)
"
```

---

## 4. Stripe Integration & Webhook Troubleshooting

### Simulating a Stripe Payment
To simulate an incoming Stripe payment without connecting an external webhook:
```bash
PYTHONPATH=apps/api apps/api/.venv/bin/python -m app.cli stripe-simulate-payment <INVOICE_UUID>
```

### Resolving Payment Reviews (Needs Review Queue)
1. Navigate to `/payments` in the staff UI.
2. Click on the **Needs Review** tab.
3. Review mismatched amounts or overpayments.
4. Select **Resolve** to mark as `Applied`, `Refunded`, or `Ignored` with an audit note.

---

## 5. Performance Verification

Run the automated benchmark suite to verify API response latency (p95 < 2s target):
```bash
make perf
```
All critical endpoints report request counts, p50, p95, and pass/fail status.
