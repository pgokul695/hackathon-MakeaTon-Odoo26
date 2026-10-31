# ADR 0001: Core Architecture, API, and Data Conventions

## Status
Accepted

## Context
Brightloop Software is building a Subscription Management Platform handling recurring subscriptions, quotations, automated invoicing, taxes, discounts, payments, customer self-service, and financial reporting. Financial correctness, auditability, operational stability, and developer consistency across backend and frontend teams are paramount.

## Decision Drivers
- **Zero Financial Discrepancies**: Floating-point rounding errors are unacceptable in billing.
- **Auditability and Lineage**: Financial figures on invoices must reflect agreed prices at generation time, not mutable live product tables.
- **Consistency**: Explicit separation of concerns between HTTP routing, business domains, and persistence.
- **Performance & Predictability**: Pagination must scale linearly without `OFFSET` degradation.
- **Type Safety**: End-to-end typing across schemas, API contracts, and database models.

## Architectural Conventions

### 1. Timestamps: Strictly UTC and Timezone-Aware
- All timestamps stored in PostgreSQL MUST use `TIMESTAMP WITH TIME ZONE` (`DateTime(timezone=True)`).
- Application code MUST generate timestamps in UTC (`datetime.now(timezone.utc)`).
- Serialized dates and timestamps in API responses MUST conform to ISO 8601 (RFC 3339) with explicit UTC offset (`+00:00` or `Z`).
- Frontend applications parse ISO strings and format to the user's localized time only in view rendering.

### 2. Monetary Values: Numeric(12,2) and Immutable Snapshots
- **Storage Type**: Money is strictly stored as `Numeric(12, 2)` (or PostgreSQL `DECIMAL(12, 2)`). Floating point types (`float`, `real`, `double precision`) are banned from all monetary fields.
- **Python Representation**: Monetary figures in domain services and models use Python's `decimal.Decimal`.
- **Immutable Document Snapshots**: When generating quotations, invoices, and payment receipts, all unit prices, tax rates, applied discounts, and totals are copied directly onto the document line items. They are never computed dynamically from living product records that could change in the future.
- **Frontend Display**: Formatted with standard `Intl.NumberFormat` with tabular numerals (`font-variant-numeric: tabular-nums`) to prevent jitter in tables and summaries.

### 3. Layered Architecture: Routers -> Services -> Repositories
- **Routers (`app/api/`)**:
  - Accept HTTP requests, enforce authentication/authorization (in Phase 1+), validate incoming parameters via Pydantic schemas, invoke domain services, and return explicit response schemas.
  - Routers contain ZERO business logic, pricing logic, or direct database queries.
- **Services (`app/services/`)**:
  - Encapsulate domain rules, transactional workflows, billing calculations, and coordination between repositories and third-party integrations (e.g. Stripe, Resend).
- **Repositories (`app/repositories/`)**:
  - Isolate SQLAlchemy query generation, filtering, joins, and persistence operations.
  - Return ORM models or mapped data transfers.

### 4. Pagination: Keyset Pagination
- All collection/list endpoints will utilize keyset (cursor-based) pagination rather than `OFFSET/LIMIT`.
- Standard pagination tokens encode cursor identifiers (such as `created_at` + `id`) to ensure consistent `O(1)` index seek performance across arbitrarily large datasets.

### 5. API Schemas and Contracts: Pydantic v2 with Explicit Response Models
- All endpoints must declare explicit `response_model` classes.
- Generic `dict` or untyped JSON responses are prohibited.
- Consistent error envelopes are enforced across validation failures (422), client/HTTP errors (4xx), and internal failures (500):
  ```json
  {
    "error": {
      "code": "STRING_CODE",
      "message": "Human readable message",
      "details": null,
      "request_id": "uuid-v4"
    }
  }
  ```
- Stack traces are never leaked in API responses.

### 6. Design System and Styling Tokens
- All UI colors, border radii, surfaces, typography, and chart palettes are managed in `apps/web/src/styles/tokens.css`.
- Hardcoding hex, HSL, or arbitrary color codes anywhere in frontend component files is prohibited.
- Recharts visualizations bind to `--chart-*` CSS variables to support live instant theme switching without re-mounting or flickering.

## Consequences
- Clean modular structure allowing multiple engineers to build billing, auth, and reporting concurrently.
- Absolute data integrity for financial audit compliance.
- Predictable and strictly typed API client generation (`openapi-typescript`).
