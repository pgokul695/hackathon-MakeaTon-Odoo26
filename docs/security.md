# Brightloop Security Architecture & Policy

## 1. Authentication & Token Lifecycle

- **Argon2id Password Hashing**: Passwords are hashed using RFC 9106 Argon2id parameters (64MB memory, 2 iterations, 1 parallelism).
- **Strict Password Policy**:
  - Minimum 9 characters (strictly > 8).
  - Maximum 128 characters.
  - Requires at least one uppercase letter, one lowercase letter, and one special character.
- **Access & Refresh Tokens**:
  - Short-lived Access Tokens (15 minutes) kept in-memory ONLY on the frontend (never stored in `localStorage` or `sessionStorage`).
  - Refresh Tokens stored in secure, `httpOnly`, `SameSite=Lax` browser cookies with single-flight rotation and automatic session revocation upon replay detection.

---

## 2. Role-Based Access Control (RBAC)

The system enforces a granular RBAC matrix across two user classes:

| Role | Domain | Permissions |
| :--- | :--- | :--- |
| **admin** | Staff | Complete access: user management, billing configuration, subscription modifications, payment voiding, audits, and reports. |
| **finance** | Staff | Invoices, payment records, voids, dunning reminders, and dashboard reporting. |
| **sales** | Staff | Customers, quotation templates, proposals, and subscription activations. |
| **support**| Staff | Read-only visibility into customer subscriptions, invoices, and status. |
| **customer**| Portal | Self-service portal: subscription pause/resume/renew/close, invoice PDF downloads, and online payments. |

---

## 3. Owner-Scoping 404 Security Contract

To prevent resource enumeration and unauthorized access:
- When a customer user requests an entity belonging to another customer (`/api/v1/me/subscriptions/{id}`, `/api/v1/me/invoices/{id}`), the API returns **HTTP 404 Not Found** (never HTTP 403 Forbidden).
- Draft invoices are strictly omitted from customer listings and detail routes, returning 404 if accessed directly by a customer before confirmation.

---

## 4. Financial Integrity & Concurrency Protection

- **Row-Level Locking**: Invoice mutations and payment recordings acquire `FOR UPDATE` row locks to prevent simultaneous race conditions.
- **Overpayment Prevention**: Payments exceeding the current `amount_due` are rejected with `PAYMENT_EXCEEDS_BALANCE` (HTTP 422).
- **Audit Trails**: Every mutation records actor identity, target entity, previous state, new state, and IP/user-agent metadata in an append-only `audit_logs` table.

---

## 5. Security Headers & Network Hygiene

Both FastAPI backend and Next.js frontend enforce standard protective HTTP response headers:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: SAMEORIGIN` / `DENY`
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
