# Brightloop Live Demo & Screen Sharing Script

This script provides an exact 5-minute walkthrough for video demos, judge presentations, and screen recordings of the Brightloop Subscription Platform.

---

## 🔑 Login Credentials

| Role | Email | Password | Target URL |
| :--- | :--- | :--- | :--- |
| **Staff / Admin** | `admin@brightloop.software` *(or `admin@gokulp.online`)* | `BrightloopAdmin@2026!` | `http://localhost:3000/login` |
| **Customer Portal** | `peter@initech.com` | `CustomerPortal@2026!` | `http://localhost:3000/login` |

---

## 🎬 Demo Flow (5-Step Walkthrough)

### Step 1: Staff Finance Dashboard (0:00 - 1:15)
1. Log in as `admin@brightloop.software`.
2. Lands on the **Finance & Revenue Dashboard** (`/dashboard`).
3. Point out:
   - **6 Live KPI StatCards**: MRR, Invoiced Billings, Collections, Collection Rate %, Overdue Receivables, and Active Subscriptions with period deltas.
   - **Preset Filter**: Toggle between "This Month", "30 Days", "This Quarter" to show dynamic timeseries updates.
   - **Interactive Charts**:
     - *Billed vs. Collected Area Chart*: Visualizes revenue realization velocity.
     - *Receivables Ageing Bar Chart*: Demonstrates 30/60/90-day overdue distribution.
     - *Payment Methods Donut*: Displays Stripe test card payments alongside bank transfers.
   - **Actionable Overdue List**: Click "Send Reminder" on an overdue invoice to trigger rate-limited dunning notifications.

---

### Step 2: Invoice Management & PDF Generation (1:15 - 2:15)
1. Navigate to **Invoices** (`/invoices`) in the sidebar.
2. Open any confirmed invoice (e.g. `INV-2026-0001`).
3. Show the **Paper-Sheet Layout**:
   - Itemized line items, GST breakdown, and dynamic status stamps.
4. Click **Download PDF** to show the GST-compliant PDF invoice rendered with WeasyPrint.
5. Click **Record Payment** dialog:
   - Enter payment amount (note live remaining balance check and overpayment validation).
   - Record an offline payment (Cash / Bank Transfer) or copy the Stripe payment link.

---

### Step 3: Payments & Review Queue (2:15 - 3:00)
1. Navigate to **Payments** (`/payments`).
2. Show the multi-channel transaction ledger.
3. Switch to the **Needs Review** tab:
   - Highlight the discrepancy resolution workflow for unmatched transactions.
   - Show how staff can resolve transactions as `Applied`, `Refunded`, or `Ignored` with full audit logs.

---

### Step 4: Customer Self-Service Portal (3:00 - 4:15)
1. Open an incognito window or log out and log in as `peter@initech.com`.
2. Notice automatic routing to `/portal`.
3. Highlight customer self-service capabilities:
   - **Overview**: Active plan summary, next invoice estimate, and pending invoice pay button.
   - **Subscriptions** (`/portal/subscriptions`):
     - View subscription details.
     - Demonstrate self-service **Pause** and **Resume** buttons.
     - Show **Cancel/Close** dialog requiring a cancellation reason.
   - **Invoices & Receipts** (`/portal/invoices`):
     - Click **Download PDF** for past invoices.
     - Click **Pay Now** to launch the secure Stripe test checkout session.
   - **Payment History** (`/portal/payments`):
     - Real-time transaction history and payment receipts.

---

### Step 5: System Health & Performance Proof (4:15 - 5:00)
1. Open terminal and run:
   ```bash
   make perf
   ```
2. Display the performance benchmark summary:
   - All critical endpoints report **PASS** with p95 < 150ms (well within the < 2s SLA).
3. Conclude the demonstration.
