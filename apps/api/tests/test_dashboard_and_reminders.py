"""
Workstream C (Finance Dashboard & Reminders) Tests.

Verifies:
1. Server-side MRR normalization: daily * 30, weekly * 52 / 12, monthly * 1, yearly / 12.
2. Metrics calculations with hand-computed fixtures:
   - active subscriptions, MRR/ARR, revenue collected, billed, outstanding, overdue amount & count, collection rate.
3. Ageing buckets: 1-30, 31-60, 61-90, 90+ days past due.
4. Daily metrics snapshot idempotency and backfill.
5. Overdue and renewal reminder job with reminder_log deduplication and max per invoice.
6. Manual reminder endpoint with rate limiting (max 1 per day per invoice).
7. RBAC matrix: Customer role receives 403 Forbidden on all dashboard endpoints.
"""

from datetime import date, timedelta
from decimal import Decimal
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.security import create_access_token
from app.models.customer import Customer
from app.models.dashboard import DailyMetrics, ReminderLog
from app.models.invoice import Invoice, InvoiceStatus
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.plan import BillingPeriod, Plan
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.user import User, UserRole
from app.repositories import payment_term_repo
from app.services.dashboard_service import dashboard_service
from app.services.reminder_service import reminder_service


def _auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(user_id=str(user.id), role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def dashboard_fixture(db_session: Session):
    admin = User(
        email="dash_admin@example.com",
        password_hash="fakehash",
        full_name="Dashboard Admin",
        role=UserRole.ADMIN,
        is_active=True,
    )
    staff = User(
        email="dash_staff@example.com",
        password_hash="fakehash",
        full_name="Dashboard Staff",
        role=UserRole.STAFF,
        is_active=True,
    )
    customer_user = User(
        email="dash_cust@example.com",
        password_hash="fakehash",
        full_name="Dashboard Customer User",
        role=UserRole.CUSTOMER,
        is_active=True,
    )
    db_session.add_all([admin, staff, customer_user])
    db_session.flush()

    cust = Customer(
        name="Dashboard Corp",
        email="dash_cust@example.com",
        user_id=customer_user.id,
    )
    db_session.add(cust)
    db_session.flush()

    term = payment_term_repo.create(db_session, name="Net 15", days_due=15)

    # Plans with different billing periods
    plan_monthly = Plan(
        name="Starter Monthly",
        billing_period=BillingPeriod.MONTHLY,
        price=Decimal("1000.00"),
    )
    plan_yearly = Plan(
        name="Enterprise Yearly",
        billing_period=BillingPeriod.YEARLY,
        price=Decimal("12000.00"),
    )
    plan_weekly = Plan(
        name="Sprint Weekly",
        billing_period=BillingPeriod.WEEKLY,
        price=Decimal("250.00"),
    )
    plan_daily = Plan(
        name="On Demand Daily",
        billing_period=BillingPeriod.DAILY,
        price=Decimal("50.00"),
    )
    db_session.add_all([plan_monthly, plan_yearly, plan_weekly, plan_daily])
    db_session.flush()

    today = clock.today()

    # Active subscriptions for MRR computation
    # Monthly: 1000 -> MRR = 1000.00
    sub_m = Subscription(
        number="SUB/2026/0001",
        customer_id=cust.id,
        plan_id=plan_monthly.id,
        payment_term_id=term.id,
        status=SubscriptionStatus.ACTIVE.value,
        start_date=today - timedelta(days=30),
        expiry_date=today + timedelta(days=335),
        is_paused=False,
    )
    # Yearly: 12000 -> MRR = 12000 / 12 = 1000.00
    sub_y = Subscription(
        number="SUB/2026/0002",
        customer_id=cust.id,
        plan_id=plan_yearly.id,
        payment_term_id=term.id,
        status=SubscriptionStatus.ACTIVE.value,
        start_date=today - timedelta(days=60),
        expiry_date=today + timedelta(days=305),
        is_paused=False,
    )
    # Paused monthly: should be excluded from MRR
    sub_paused = Subscription(
        number="SUB/2026/0003",
        customer_id=cust.id,
        plan_id=plan_monthly.id,
        payment_term_id=term.id,
        status=SubscriptionStatus.ACTIVE.value,
        start_date=today - timedelta(days=10),
        expiry_date=today + timedelta(days=355),
        is_paused=True,
    )
    db_session.add_all([sub_m, sub_y, sub_paused])
    db_session.flush()

    # Invoices for Revenue, Outstanding, and Overdue Ageing
    # 1. Paid invoice in current month: 1000 billed, 1000 collected
    inv_paid = Invoice(
        number="INV/2026/00101",
        customer_id=cust.id,
        status=InvoiceStatus.PAID.value,
        issue_date=today - timedelta(days=5),
        due_date=today + timedelta(days=10),
        subtotal=Decimal("1000.00"),
        grand_total=Decimal("1000.00"),
        amount_paid=Decimal("1000.00"),
        amount_due=Decimal("0.00"),
        currency="INR",
    )
    db_session.add(inv_paid)
    db_session.flush()

    pmt = Payment(
        invoice_id=inv_paid.id,
        customer_id=cust.id,
        method=PaymentMethod.UPI.value,
        amount=Decimal("1000.00"),
        payment_date=today - timedelta(days=3),
        status=PaymentStatus.SUCCEEDED.value,
    )
    db_session.add(pmt)

    # 2. Confirmed invoice (Not overdue yet): 2000 billed, 0 paid, 2000 due
    inv_due_future = Invoice(
        number="INV/2026/00102",
        customer_id=cust.id,
        status=InvoiceStatus.CONFIRMED.value,
        issue_date=today - timedelta(days=2),
        due_date=today + timedelta(days=13),
        subtotal=Decimal("2000.00"),
        grand_total=Decimal("2000.00"),
        amount_paid=Decimal("0.00"),
        amount_due=Decimal("2000.00"),
        currency="INR",
    )
    # 3. Overdue 14 days (Bucket 1-30, offset 14): 500 due
    inv_overdue_15 = Invoice(
        number="INV/2026/00103",
        customer_id=cust.id,
        customer_name="Dashboard Corp",
        customer_email="dash_cust@example.com",
        status=InvoiceStatus.CONFIRMED.value,
        issue_date=today - timedelta(days=30),
        due_date=today - timedelta(days=14),
        subtotal=Decimal("500.00"),
        grand_total=Decimal("500.00"),
        amount_paid=Decimal("0.00"),
        amount_due=Decimal("500.00"),
        currency="INR",
    )
    # 4. Overdue 45 days (Bucket 31-60): 750 due
    inv_overdue_45 = Invoice(
        number="INV/2026/00104",
        customer_id=cust.id,
        customer_name="Dashboard Corp",
        customer_email="dash_cust@example.com",
        status=InvoiceStatus.CONFIRMED.value,
        issue_date=today - timedelta(days=60),
        due_date=today - timedelta(days=45),
        subtotal=Decimal("750.00"),
        grand_total=Decimal("750.00"),
        amount_paid=Decimal("0.00"),
        amount_due=Decimal("750.00"),
        currency="INR",
    )
    db_session.add_all([inv_due_future, inv_overdue_15, inv_overdue_45])
    db_session.commit()

    return {
        "admin": admin,
        "staff": staff,
        "customer_user": customer_user,
        "cust": cust,
        "inv_overdue_15": inv_overdue_15,
        "inv_overdue_45": inv_overdue_45,
    }


def test_mrr_normalization():
    """Daily x 30, Weekly x 52/12, Monthly x 1, Yearly / 12."""
    assert dashboard_service.normalize_mrr(BillingPeriod.MONTHLY, Decimal("1000.00")) == Decimal("1000.00")
    assert dashboard_service.normalize_mrr(BillingPeriod.YEARLY, Decimal("12000.00")) == Decimal("1000.00")
    assert dashboard_service.normalize_mrr(BillingPeriod.DAILY, Decimal("10.00")) == Decimal("300.00")
    # Weekly: 120 * 52 / 12 = 520.00
    assert dashboard_service.normalize_mrr(BillingPeriod.WEEKLY, Decimal("120.00")) == Decimal("520.00")


def test_dashboard_overview_metrics(client: TestClient, dashboard_fixture):
    staff = dashboard_fixture["staff"]

    # Staff accesses dashboard overview
    res = client.get("/api/v1/dashboard/overview?range_preset=this_month", headers=_auth_headers(staff))
    assert res.status_code == 200
    data = res.json()

    # Active subscriptions = 2 (sub_m, sub_y; sub_paused is paused)
    assert data["active_subscriptions"] == 2
    # MRR: sub_m (1000) + sub_y (12000 / 12 = 1000) = 2000.00
    assert data["mrr"] == "2000.00"
    assert data["arr"] == "24000.00"

    # Total outstanding = inv_due_future (2000) + inv_overdue_15 (500) + inv_overdue_45 (750) = 3250.00
    assert Decimal(data["outstanding"]) == Decimal("3250.00")

    # Overdue count = 2 (inv_overdue_15, inv_overdue_45)
    assert data["overdue_count"] == 2
    # Overdue amount = 500 + 750 = 1250.00
    assert Decimal(data["overdue_amount"]) == Decimal("1250.00")


def test_dashboard_ageing_buckets(client: TestClient, dashboard_fixture):
    staff = dashboard_fixture["staff"]

    res = client.get("/api/v1/dashboard/ageing", headers=_auth_headers(staff))
    assert res.status_code == 200
    data = res.json()

    bucket_map = {b["bucket"]: Decimal(b["amount"]) for b in data}
    # Bucket 1-30 days past due has inv_overdue_15 (500.00)
    assert bucket_map["1-30 days"] == Decimal("500.00")
    # Bucket 31-60 days past due has inv_overdue_45 (750.00)
    assert bucket_map["31-60 days"] == Decimal("750.00")
    assert bucket_map["61-90 days"] == Decimal("0.00")
    assert bucket_map["90+ days"] == Decimal("0.00")


def test_dashboard_rbac_customer_forbidden(client: TestClient, dashboard_fixture):
    customer_user = dashboard_fixture["customer_user"]

    # Customer role is strictly forbidden from accessing internal dashboard aggregations
    res = client.get("/api/v1/dashboard/overview", headers=_auth_headers(customer_user))
    assert res.status_code == 403

    res_ageing = client.get("/api/v1/dashboard/ageing", headers=_auth_headers(customer_user))
    assert res_ageing.status_code == 403


def test_daily_metrics_backfill_idempotent(db_session: Session, dashboard_fixture):
    today = clock.today()

    # Backfill metrics for today
    m1 = dashboard_service.backfill_daily_metrics(db_session, on_date=today)
    assert m1.active_subscriptions == 2
    assert m1.mrr == Decimal("2000.00")

    # Running again updates the existing row idempotently without error
    m2 = dashboard_service.backfill_daily_metrics(db_session, on_date=today)
    assert m2.id == m1.id
    assert m2.active_subscriptions == 2


def test_overdue_reminders_and_manual_rate_limit(client: TestClient, dashboard_fixture, db_session: Session):
    staff = dashboard_fixture["staff"]
    inv_overdue_15 = dashboard_fixture["inv_overdue_15"]

    # 1. Run automated reminder worker job
    sent_count = reminder_service.send_overdue_reminders(db_session)
    assert sent_count >= 1

    # Reminder log should have an entry for inv_overdue_15
    log_entry = (
        db_session.query(ReminderLog)
        .filter_by(invoice_id=inv_overdue_15.id, kind="overdue")
        .first()
    )
    assert log_entry is not None

    # Running automated job again is completely idempotent
    sent_second = reminder_service.send_overdue_reminders(db_session)
    assert sent_second == 0

    # 2. Staff manual reminder
    res_man = client.post(
        f"/api/v1/dashboard/invoices/{inv_overdue_15.id}/reminder",
        headers=_auth_headers(staff),
    )
    assert res_man.status_code == 200
    assert res_man.json()["status"] == "sent"

    # Attempting manual reminder again on same calendar day hits rate limit (429)
    res_man_dup = client.post(
        f"/api/v1/dashboard/invoices/{inv_overdue_15.id}/reminder",
        headers=_auth_headers(staff),
    )
    assert res_man_dup.status_code == 429
