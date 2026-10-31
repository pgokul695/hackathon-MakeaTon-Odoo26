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

---

## Architecture & Conventions (Summary of ADR 0001)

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
