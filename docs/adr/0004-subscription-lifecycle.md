# ADR 0004: Subscription Lifecycle, State Machine, and Business Time

## Status
Accepted

## Context
Brightloop Software requires a robust subscription management and lifecycle engine supporting:
- Customer records (staff-created and portal-linked).
- Quotations with validity windows and customer acceptance.
- Explicit state transitions with row-level pessimistic locking (`SELECT ... FOR UPDATE`).
- Gating by plan lifecycle flags (`closable`, `pausable`, `renewable`, `auto_close`).
- Clean separation between storage time (UTC) and business operations time (`BUSINESS_TIMEZONE`, default `Asia/Kolkata`).
- Full auditability via append-only `subscription_events` and `audit_log`.

## Architectural Decisions

### 1. Business Time and Injectable Clock
- **UTC for Storage**: All timestamps (`created_at`, `updated_at`, `confirmed_at`, `activated_at`, `closed_at`, `paused_at`) are stored in PostgreSQL as `TIMESTAMP WITH TIME ZONE` in UTC.
- **Business-Local Date Comparisons**: All business concepts of "today", validity expiry, start date checks, and worker schedules evaluate against the local business calendar in `BUSINESS_TIMEZONE` (`Asia/Kolkata`).
- **Injectable Clock**: Implemented in `app.core.clock.Clock`. Domain logic never invokes `datetime.now()` or `date.today()` directly. Test suites can freeze or travel in time deterministically via `clock.set_time()`.

### 2. State Machine & Transition Matrix

The subscription lifecycle is governed by an explicit state transition table:

| From State | Action | Target State | Guards & Requirements |
| :--- | :--- | :--- | :--- |
| `draft` | `send_quotation` | `quotation` | At least 1 line item; sets `quotation_date = today` and `valid_until = quotation_date + validity_days`. Optional customer email. |
| `draft` | `cancel` | `closed` | Reason required. |
| `draft` | `delete` | *(deleted)* | Permanent removal from database. (Only draft subscriptions may be deleted). |
| `quotation` | `confirm` | `confirmed` | `today <= valid_until` (not expired); `start_date >= today`; plan available; products active; line quantities $\ge \text{plan.min_quantity}$. Sets `confirmed_at`. |
| `quotation` | `extend_validity` | `quotation` | `new_valid_until >= today`. Sets `valid_until` and logs `validity_extended` event. |
| `quotation` | `cancel` | `closed` | Reason required. |
| `confirmed` | `activate` | `active` | `start_date <= today`. Sets `activated_at` and `next_billing_date = start_date`. (Also processed by daily worker). |
| `confirmed` | `cancel` | `closed` | Reason required. |
| `confirmed` | `change_lines` | `confirmed` | Reason required. Takes effect next invoice. Line quantities $\ge \text{plan.min_quantity}$. Logs `lines_changed` diff event. |
| `active` | `pause` | `active` (`is_paused=True`) | Requires `plan.pausable == True`. Sets `paused_at`. Billing engine skips paused subscriptions. |
| `active` | `resume` | `active` (`is_paused=False`) | Clears `paused_at`. If `next_billing_date < today`, sets `next_billing_date = today` (no catch-up billing for paused time). |
| `active` | `close` | `closed` | Requires `plan.closable == True`. Reason required (`completed`, `cancelled`, `customer_request`, `non_payment`, `other`). Sets `closed_at`. |
| `active` | `renew` | *(creates new draft)* | Requires `plan.renewable == True`. Original stays active. Creates new `draft` with `start_date = expiry_date + 1 day`, current catalog prices, and same duration. At most 1 open renewal. |
| `active` | `change_lines` | `active` | Reason required. Takes effect next invoice. Recomputes snapshot totals. Logs `lines_changed` diff event. |
| `closed` | `renew` | *(creates new draft)* | Allowed if `close_reason == completed` and `plan.renewable == True`. |
| `closed` | *(any)* | &mdash; | Read-only permanent history. No transitions allowed. |

### 3. Plan Capabilities Gating
Plans act as contracts governing what actions subscriptions are permitted to take:
- **`pausable`**: If `False`, calling pause returns `409 Conflict` with `PLAN_NOT_PAUSABLE`.
- **`closable`**: If `False`, manual early termination is prohibited (`PLAN_NOT_CLOSABLE`). Note: Pre-service cancellations in `draft`, `quotation`, or `confirmed` are always permitted.
- **`auto_close`**: When `True`, the worker automatically closes active subscriptions with reason `completed` on the day after `expiry_date`. When `False`, subscriptions remain `active` past expiry with derived flag `past_expiry = True`.
- **`renewable`**: If `False`, calling renew returns `409 Conflict` with `PLAN_NOT_RENEWABLE`.

### 4. Pause and Resume Billing Semantics
- Paused time is **not billed**. The subscription's `expiry_date` is unaffected.
- Upon resuming, if the scheduled `next_billing_date` lies in the past relative to today's date, it is reset to `today`. No retroactive catch-up billing is attempted for paused intervals.

### 5. Renewal Mechanics
- Renewing an active or completed subscription does not mutate the original.
- It instantiates a brand new `draft` subscription:
  - `renewal_of_id = original.id`.
  - Same customer, plan, and payment terms.
  - Line items copied from the original, but unit prices are re-resolved against current catalog prices.
  - `start_date = original.expiry_date + 1 day`.
  - `duration = original.expiry_date - original.start_date`, so `new_expiry_date = new_start_date + duration`.
  - At most one open (non-closed) renewal is allowed per subscription to avoid duplicate sales pipelines.

### 6. Line Changes and Totals Snapshot
- In `draft` and `quotation`, all fields and lines are freely editable.
- In `confirmed` and `active`, base terms lock. Line modifications are performed exclusively via `change_lines` with a mandatory reason, which logs a before/after JSON diff in `subscription_events` and recomputes the estimate totals.
- Subscriptions store cached snapshot totals (`subtotal`, `discount_total`, `tax_total`, `grand_total`) for $O(1)$ list and dashboard queries. Detail views dynamically re-run the pure pricing engine against current tax and discount rules.

### 7. Customer Portal Linking Security
- A customer record is linked to a portal `User` account strictly under two conditions:
  1. An admin or staff member sends a portal invitation, and the invitee accepts it.
  2. A self-registering user verifies their email, and their verified email matches an unlinked customer record.
- Unverified accounts cannot view or link to customer records.
- Customers without a user account can be freely created by staff for sales quotation workflows.

## Future Considerations
- Plan changes, proration, and contract amendments will be addressed in a future ADR.
