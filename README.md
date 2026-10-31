# Brightloop Software &bull; Subscription Management Platform

Enterprise Subscription Billing, Quotations, Automated Invoicing, Payments, Customer Portal, and Finance Metrics platform foundation.

---

## Architecture Overview

```
                          +-----------------------------------+
                          |      Staff / Admin Workspace      |
                          |   Next.js App Router (Tailwind)   |
                          |      http://localhost:3000        |
                          +-----------------+-----------------+
                                            |
                                            | REST API (HTTP + JSON)
                                            | X-Request-ID Tracing
                                            v
+------------------------+        +-------------------+        +------------------------+
|   Background Worker    |        |    FastAPI Core   |        |    Customer Portal     |
| (python -m app.worker) | <----> | http://localhost: | <----> |   Self-Service (Web)   |
|   60s Heartbeat Loop   |        |       8000        |        |  /portal/subscriptions |
+-----------+------------+        +---------+---------+        +------------------------+
            |                               |
            +---------------+---------------+
                            |
                            | sync psycopg3 / SQLAlchemy 2.0
                            v
              +----------------------------+
              |     PostgreSQL 16 DB       |
              |       (brightloop)         |
              |   Local host port: 5434    |
              |   Container port: 5432     |
              +----------------------------+
```

---

## Monorepo Layout

```
subscription-platform/
  apps/
    api/                      # FastAPI app + worker entrypoint (one codebase, two processes)
      app/
        core/                 # config, logging, errors, middleware, constants, security placeholders
        db/                   # engine/session, base model, UUIDMixin, TimestampMixin
        models/               # domain models (empty for now, with __init__)
        schemas/              # Pydantic v2 schemas (empty for now, with __init__)
        repositories/         # repository query layer (empty for now, with __init__)
        services/             # business domain logic (empty for now, with __init__)
        api/v1/               # routers: /health (liveness), /health/ready (db readiness)
        main.py               # create_app() factory
        worker.py             # worker process with SIGTERM/SIGINT shutdown and 60s heartbeat
      alembic/                # Alembic database migrations
      tests/                  # pytest suite with fixtures, health, errors, and request_id tests
      pyproject.toml          # uv + hatchling package definitions
      Dockerfile
    web/                      # Next.js 16 (App Router, TypeScript strict, Tailwind CSS, shadcn/ui)
      src/
        app/                  # (app), (auth), (portal) route groups + /design preview
        components/           # ui/ (shadcn), app/ (PageHeader, StatCard, etc.), charts/ (Recharts)
        styles/tokens.css     # Single source of truth for design tokens
        lib/                  # API client, typed fetch wrapper, api-types.ts
      Dockerfile
  docs/adr/                   # Architecture decision records (0001-conventions.md)
  docker-compose.yml          # Local container orchestration (postgres, api, worker, web)
  .env.example                # Documented environment variables
  Makefile                    # Developer commands (up, down, migrate, test, lint, gen-api)
  README.md
```

---

## Quick Start (Docker Compose)

### 1. Configure Environment
```bash
cp .env.example .env
```

### 2. Start Services
```bash
make up
# or: docker compose up -d --build
```
This starts:
- **PostgreSQL 16**: Container `brightloop-postgres` on port `5434` (mapped to avoid conflicts with host 5432).
- **FastAPI Core**: Container `brightloop-api` on `http://localhost:8000` (auto-runs migrations on startup).
- **Worker Process**: Container `brightloop-worker` (logs operational heartbeat every 60s).
- **Next.js Web**: Container `brightloop-web` on `http://localhost:3000`.

### 3. Verify Endpoints
- **Liveness Probe**: `http://localhost:8000/api/v1/health`
- **Readiness Probe**: `http://localhost:8000/api/v1/health/ready`
- **Interactive OpenAPI Docs**: `http://localhost:8000/api/v1/docs`
- **OpenAPI JSON**: `http://localhost:8000/api/v1/openapi.json`
- **Web App**: `http://localhost:3000`
- **Design System Preview**: `http://localhost:3000/design`

---

## Developer Commands (`make`)

| Command | Action |
| :--- | :--- |
| `make up` | Start all services via Docker Compose with build |
| `make down` | Stop and remove Docker containers and networks |
| `make logs` | Tail logs across all services |
| `make test` | Run backend `pytest` suite and web `tsc --noEmit` |
| `make lint` | Run `ruff check` on backend and `eslint` on frontend |
| `make format` | Format backend with `ruff format` and frontend with `prettier` |
| `make migrate` | Execute pending Alembic migrations |
| `make makemigration m="..."` | Generate a new Alembic migration using autogenerate |
| `make gen-api` | Extract OpenAPI spec from FastAPI and regenerate `apps/web/src/lib/api-types.ts` |
| `make preview-emails` | Render all Jinja2 email templates to `dist/email_previews/` for visual testing |

---

## Phase 1: Authentication, RBAC & Email Setup

### 1. Admin Bootstrap
There are two ways to bootstrap the primary administrator account:
1. **Automatic Startup Bootstrap**:
   Set `ADMIN_EMAIL` and `ADMIN_PASSWORD` in your `.env` file (e.g. `ADMIN_EMAIL=admin@brightloop.io` and `ADMIN_PASSWORD=AdminPass!2026`). On server startup, if no admin user exists in the database, the system will automatically create the initial administrator. The password must satisfy the password policy (min 9 chars, uppercase, lowercase, special character).
2. **CLI Creation**:
   Run the CLI directly in the `apps/api` environment:
   ```bash
   cd apps/api
   .venv/bin/python -m app.cli create-admin \
     --email admin@brightloop.io \
     --password "AdminPass!2026" \
     --full-name "System Administrator"
   ```

### 2. Email Service (Resend & Console Fallback)
Brightloop utilizes the transactional outbox pattern to decouple database transactions from external network calls:
- **Environment Variables**:
  - `RESEND_API_KEY`: API key from [Resend](https://resend.com).
  - `EMAIL_FROM`: Sender address, e.g. `Brightloop <billing@yourdomain.com>`.
  - `EMAIL_REPLY_TO`: Optional reply-to address.
- **Console Fallback in Development**:
  If `RESEND_API_KEY` is not set or empty, the email system automatically falls back to `ConsoleProvider`, which logs complete rendered emails and verification/reset links directly to the console/logs.
- **Domain Verification Note**:
  During testing, the default Resend sender (`onboarding@resend.dev`) can **only deliver emails to the email address of the Resend account owner**. To send to arbitrary user addresses, a custom domain must be verified in the Resend dashboard.
- **Previewing Email Templates**:
  To visually review the rendered Jinja2 templates (including tables and tokens):
  ```bash
  make preview-emails
  ```
  The rendered HTML previews are saved to `dist/email_previews/`.

---

## Architecture & Conventions (Summary of ADRs)

### ADR 0001: Core Architecture & Data Conventions
1. **UTC Timestamps Everywhere**: All database columns use `TIMESTAMP WITH TIME ZONE` (`DateTime(timezone=True)`); serialized in ISO 8601 with explicit offset.
2. **Strict Monetary Precision**: Money fields are stored exclusively as `Numeric(12, 2)` (never floats). Prices and applied discounts are immutably snapshotted onto quotation and invoice line items.
3. **Layered Separation of Concerns**: `Routers` &rarr; `Services` &rarr; `Repositories`. Routers validate HTTP payloads and return explicit schemas; services encapsulate domain rules; repositories manage SQL persistence.
4. **Keyset Pagination**: List collections utilize cursor-based pagination for $O(1)$ database seek performance.
5. **Uniform Error Envelope**:
   ```json
   {
     "error": {
       "code": "VALIDATION_ERROR | NOT_FOUND | INTERNAL_SERVER_ERROR",
       "message": "Human readable summary",
       "details": null,
       "request_id": "4b7b6294-f18c-4860-934d-1bbd21051939"
     }
   }
   ```
6. **Design Tokens as Single Source of Truth**: All colors, radii, shadows, and chart palettes reside in `apps/web/src/styles/tokens.css`. Zero hardcoded color literals exist in component files. Recharts dynamically bind to CSS variables for instant live theme switching.

### ADR 0002: Authentication & RBAC Conventions
1. **In-Memory Access Tokens**: Short-lived (15 min) JWT stored strictly in client memory. Never stored in localStorage or sessionStorage.
2. **Rotating Refresh Tokens with Reuse Detection**: Opaque 14-day tokens stored as SHA-256 hashes, scoped to `Path=/api/v1/auth` in `httpOnly` cookies. Rotated on each refresh; reusing an old token revokes the entire token family.
3. **Role-Based Access Control (RBAC)**: Centralized permissions enum and `ROLE_PERMISSIONS` mapping. Public registration creates `customer` accounts only; `staff` can only be invited by an `admin`.
4. **Customer Ownership Scoping**: `scope_to_owner()` automatically confines customer queries to their own tenant records.
5. **Brute-Force Lockout & Uniformity**: Accounts lock for 15 minutes after 5 consecutive failures. Generic messages prevent user enumeration.

---

## Phase 2: Catalog & Pricing Engine Setup

### 1. Catalog Models & Data Architecture
- **Products & Variants**: Multi-attribute variants with price adjustments (`Brand: Odoo +560.00`). Derived margin calculations.
- **Taxes**: Support for inclusive/exclusive pricing and scopes (`all`, `product_types`, `specific_products`).
- **Discounts**: Support for `fixed` and `percentage` discounts across `products` and `subscription` scopes with threshold and date boundaries.
- **Plans**: Recurring billing periods (`daily`, `weekly`, `monthly`, `yearly`), minimum order quantities, and lifecycle flags (`auto_close`, `closable`, `pausable`, `renewable`).
- **Quotation Templates**: Reusable quotation setups with lines, product variant selections, quantity validation, and live pricing preview calculations.

### 2. Catalog Seeding (Idempotent)
Populate realistic catalog demo data:
```bash
cd apps/api
.venv/bin/python -m app.cli seed-catalog
```
Running the seed command multiple times is safe and changes nothing if records already exist. In production environments, `--force` is required.

### 3. Pricing Engine (Pure Functional)
- Implemented in `apps/api/app/domain/pricing/` with zero database or network dependencies.
- Handles effective variant unit pricing, tax resolution, inclusive tax base extraction, and pre-tax discount evaluations with deterministic best-wins tie breaking.
- Exposed via `POST /api/v1/pricing/preview`.

### ADR 0003: Deterministic Pricing Engine & Discount Rules
1. **Pure Functional Domain**: The pricing engine is decoupled from database models and network I/O, facilitating 100% testable deterministic calculations across quotation previews, subscriptions, and invoicing.
2. **Exact Decimal Arithmetic**: Uses Python `Decimal` and `ROUND_HALF_UP` to two decimal places per line item. Grand totals are the exact sum of rounded line amounts.
3. **Inclusive & Exclusive Tax Resolution**: Handles mixed taxes per line item. Inclusive base: $\text{Base} = \frac{\text{Gross}}{1 + \sum r_i}$.
4. **Pre-Tax Discounts**: Discounts apply before tax. Line-level discounts apply to eligible products; subscription-level discounts apply across the order subtotal. Best-wins rule with deterministic tie-breaking.

---

## Phases 3-8: Subscriptions, Invoicing, Payments, Portal & Dashboard

### 1. Subscription Lifecycle & Automated Invoicing
- **State Machine**: `Draft` &rarr; `Quotation` &rarr; `Active` &rarr; `Paused` &rarr; `Closed` / `Expired`.
- **Automated Billing Run**: Daily worker job queries subscriptions where `next_billing_date <= today`, creates confirmed invoices, increments billing cycle, and enqueues tax invoice PDFs with GST calculation via WeasyPrint.

### 2. Payments & Stripe Integration (Workstream A)
- **Multi-Method Ledger**: Records card payments via Stripe alongside offline bank transfers, cash, and checks under atomic row locks (`FOR UPDATE`).
- **Overpayment Prevention**: Payments cannot exceed `amount_due`. Invoices transition to `Paid` automatically when balance hits 0.
- **Stripe Test Mode**: Generates self-service checkout links, handles webhooks idempotently, and routes discrepancies to the staff **Needs Review** queue (`/payments`).

### 3. Customer Self-Service Portal (Workstream B)
- Accessible at `/portal` for authenticated customer accounts.
- **Owner Scoping 404 Security**: Accessing unauthorized customer resources returns `404 Not Found` (never 403). Draft invoices are completely hidden.
- Customers can accept quotations, self-service pause/resume/renew subscriptions, download invoice PDFs, view transaction receipts, and click "Pay Now" with Stripe.

### 4. Finance & Operations Dashboard (Workstream C)
- Live staff analytics at `/dashboard`:
  - 6 KPI StatCards: MRR, Invoiced Billings, Collections, Collection Rate %, Overdue Balance, and Active Subscriptions.
  - Interactive Recharts: Billed vs. Collected Area Chart, Receivables Ageing Bars, Payment Methods Donut, and Plan Mix.
  - Actionable Overdue Invoices table with rate-limited reminder dunning emails.

---

## Demo & Testing Credentials

| Role | Username / Email | Password | Access Area |
| :--- | :--- | :--- | :--- |
| **System Admin** | `admin@brightloop.software` *(or `admin@gokulp.online`)* | `BrightloopAdmin@2026!` | Staff Web (`http://localhost:3000/dashboard`) |
| **Customer Portal** | `peter@initech.com` | `CustomerPortal@2026!` | Customer Portal (`http://localhost:3000/portal`) |

---

## Verification & Benchmarks

```bash
# 1. Run all 209 backend unit & integration tests
make test

# 2. Run automated performance benchmark (p95 < 2s SLA proof)
make perf

# 3. Simulate a Stripe payment on an invoice
PYTHONPATH=apps/api apps/api/.venv/bin/python -m app.cli stripe-simulate-payment <INVOICE_UUID>
```


