# ADR 0008: System Hardening, Security Architecture & Operational Verification

## Status
Accepted

## Context
As Brightloop transitions from feature completion to production readiness, the system requires end-to-end security hardening, deterministic performance verification, complete tokens-only styling compliance, and robust operational tooling.

## Decisions

1. **Security Headers Middleware**:
   - Both backend FastAPI and frontend Next.js enforce strict security headers:
     - `X-Content-Type-Options: nosniff`
     - `X-Frame-Options: SAMEORIGIN` / `DENY`
     - `X-XSS-Protection: 1; mode=block`
     - `Referrer-Policy: strict-origin-when-cross-origin`
     - `Permissions-Policy: camera=(), microphone=(), geolocation=()`
   - Protects against MIME sniffing, clickjacking, and unintended device permissions.

2. **Owner-Scoping 404 Contract**:
   - Customer portal endpoints accessing unauthorized resources return `404 Not Found` rather than `403 Forbidden`.
   - Prevents enumeration attacks where malicious actors probe for entity existence by observing 403 vs 404 status codes.

3. **Performance Guarantees (`make perf`)**:
   - Automated benchmark suites measure p50, p95, and maximum latency across authenticated endpoints.
   - Guaranteed SLA: all read and write APIs maintain p95 latency under 2.0 seconds with indexed relational structures and pre-aggregated daily metrics.

4. **Chitra Design System Token Discipline**:
   - Zero raw hex codes in UI components; all styling binds to semantic CSS tokens (`bg-surface`, `text-text`, `border-border`, `bg-primary`, `text-success`, `border-danger`).
   - Raw hex values are strictly confined to external HTML/PDF templates (Jinja2 / WeasyPrint) where CSS variable resolution is unsupported by external email clients.

## Consequences
- Enterprise-grade posture meeting modern SaaS security standards.
- Consistent, predictable user experience across light and dark modes.
