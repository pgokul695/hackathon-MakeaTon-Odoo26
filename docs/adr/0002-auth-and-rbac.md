# ADR 0002: Authentication, Authorization (RBAC), and Session Security

## Status
Accepted

## Context
Brightloop Software requires a robust, defense-in-depth authentication and role-based access control (RBAC) foundation. The platform serves three distinct user classes:
1. **Administrators (`admin`)**: Complete system authority across workspace configuration, staff provisioning, catalog definition, subscriptions, and financial audit.
2. **Staff (`staff`)**: Internal operators handling subscription management, billing workflows, invoicing, and payment processing, without administrative or user-management capabilities.
3. **Customers (`customer`)**: External buyers accessing their self-service portal, strictly restricted to viewing and managing their own subscriptions, payment methods, and invoices.

Security, session integrity, absence of user enumeration, strict token revocation, and resilient cookie scoping are essential to protecting multi-tenant billing data.

## Architectural Decisions

### 1. Token Architecture and Lifecycle
- **Access Tokens (JWT)**:
  - Short-lived (15 minutes).
  - Claims: `sub` (User ID), `role` (admin|staff|customer), `jti` (unique UUID), `exp`, `iat`.
  - Cryptographically signed with HMAC-SHA256 (`JWT_SECRET`).
  - Stored **in-memory only** on the frontend client (`AuthProvider` state). It is never written to `localStorage` or `sessionStorage` to mitigate Cross-Site Scripting (XSS) credential exfiltration.
- **Refresh Tokens (Opaque + Rotation)**:
  - Cryptographically secure 256-bit random tokens (`secrets.token_urlsafe(32)`).
  - Stored server-side **only as SHA-256 hashes** (`token_hash`) in the `refresh_tokens` table. Raw tokens are never persisted.
  - Stored on the client in an `httpOnly`, `Secure` (in production), `SameSite=Lax` cookie scoped strictly to `Path=/api/v1/auth`.
  - **Rotation on Every Refresh**: Presenting a refresh token invalidates it and issues a replacement in the same family.
  - **Reuse Detection**: If a revoked or already-replaced refresh token is presented, the entire family (`family_id`) is instantly revoked. This flags session hijacking and invalidates all related client sessions.
- **Session Hint Cookie**:
  - A lightweight, non-sensitive cookie (`session_hint=1; Path=/; SameSite=Lax`) is set alongside authentication cookies.
  - Enables Next.js App Router edge middleware to fast-path unauthenticated users away from protected route groups without network latency. Real authorization is strictly enforced by the API.

### 2. Password Policy and Hashing
- **Hashing Algorithm**: Argon2id via `argon2-cffi` (`time_cost=3`, `memory_cost=65536` KiB, `parallelism=4`).
- **Rehashing**: Login verifications check `hasher.check_needs_rehash(hash)` and rehash transparently if cryptographic parameters evolve.
- **Password Rules**:
  - Minimum 9 characters (strictly `> 8`).
  - Maximum 128 characters.
  - At least one uppercase letter (`[A-Z]`).
  - At least one lowercase letter (`[a-z]`).
  - At least one special/punctuation character (`[!@#$%^&*(),.?":{}|<>]`).
- **Structured Validation Errors**: The server returns every unmet rule simultaneously under the `VALIDATION_ERROR` error code. The frontend mirrors these rules using a live 4-point interactive checklist.

### 3. Role-Based Access Control (RBAC) Framework
- **Centralized Declarations (`app/core/permissions.py`)**:
  - Permissions are declared as explicit string constants (`Permission` enum).
  - Pre-declared for subsequent phases:
    - User management: `user:manage`
    - Catalog: `product:read`, `product:write`, `plan:read`, `plan:write`, `tax:read`, `tax:write`, `discount:read`, `discount:write`, `template:read`, `template:write`
    - Subscriptions: `subscription:read`, `subscription:write`, `subscription:confirm`, `subscription:close`
    - Invoicing: `invoice:read`, `invoice:write`, `invoice:confirm`, `invoice:cancel`, `invoice:send`
    - Payments: `payment:read`, `payment:record`
    - Reports: `report:read`
    - Customer Portal: `portal:own`
- **Role Permission Mapping (`ROLE_PERMISSIONS`)**:
  - `admin`: All permissions (`*`).
  - `staff`: All read permissions, subscription write/confirm, invoice write/confirm/cancel/send, payment read/record, report read. Denied `user:manage` and catalog write access.
  - `customer`: `portal:own` only.
- **FastAPI Dependencies**:
  - `get_current_user`: Verifies the Bearer JWT and confirms user `is_active=True`.
  - `require_roles(*roles)`: Returns 403 Forbidden with standard error envelope if role does not match.
  - `require_permissions(*permissions)`: Enforces granular capability checks.
  - `scope_to_owner(query, current_user)`: Reusable query scoping helper that restricts queries to `customer_id == current_user.id` for customer accounts.

### 4. Brute-Force Protection and Rate Limiting
- **Account Lockout**: 5 consecutive invalid login attempts locks the account for 15 minutes (`locked_until`).
- **Generic Error Parity**: Unknown emails and invalid passwords return the identical message (`"Invalid email or password."`) and error code (`AUTHENTICATION_ERROR`), preventing account enumeration.
- **Rate Limiting**:
  - Implemented as an in-memory sliding window limiter (`InMemoryRateLimiter`).
  - Applied per-IP and per-email to sensitive endpoints: `/auth/login`, `/auth/register`, `/auth/forgot-password`, `/auth/resend-verification`, `/auth/accept-invite`.
  - Defined behind a clean `RateLimiter` interface to allow seamless drop-in swapping for Redis (`RedisRateLimiter`) in distributed cluster environments without changing endpoint signatures.

### 5. Email Outbox Pattern & Resend Integration
- **Transactional Outbox**: All outgoing emails (`verify_email`, `welcome`, `password_reset`, `password_changed`, `staff_invite`) are written atomically to `email_outbox` in the same database transaction as the business event.
- **Worker Delivery**: Background worker polls the outbox with `FOR UPDATE SKIP LOCKED`, records provider message IDs, and implements exponential backoff retry up to 5 attempts.
- **Provider Architecture**:
  - Official Resend Python SDK (`ResendProvider`) when `RESEND_API_KEY` is provided.
  - `ConsoleProvider` fallback in development logging complete links and HTML templates.
- **Templates**: Jinja2 table-based, mobile-safe responsive HTML and plain-text templates using strict design tokens (`#0c2a4d`, `#eef2f7`, `#1d56b8`).

## Future Work & Next Steps
- **Multi-Factor Authentication (MFA/TOTP)**: Will be addressed in a future ADR (Time-based One-Time Password RFC 6238, backup recovery codes, and step-up authentication on sensitive operations).
- **Redis Rate Limiting**: Production deployment swap from `InMemoryRateLimiter` to Redis-backed distributed token bucket.
