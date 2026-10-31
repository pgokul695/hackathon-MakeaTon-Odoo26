from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy.orm import Session

from app.core.clock import Clock
from app.models.plan import BillingPeriod
from app.models.product import ProductType
from app.models.subscription import Subscription, SubscriptionCloseReason, SubscriptionStatus
from app.repositories import (
    customer_repo,
    payment_term_repo,
    plan_repo,
    product_repo,
    subscription_repo,
)
from app.services.lifecycle_service import LifecycleService
from tests.conftest import test_engine


class FakeClock(Clock):
    def __init__(self, current_dt: datetime) -> None:
        super().__init__(tz_name="Asia/Kolkata")
        self._current = current_dt

    def now(self) -> datetime:
        return self._current

    def set_datetime(self, new_dt: datetime) -> None:
        self._current = new_dt


@pytest.fixture
def lifecycle_setup(db_session: Session):
    term = payment_term_repo.create(db_session, name="Net 30", days_due=30)
    cust = customer_repo.create(
        db_session, name="Lifecycle Test Cust", email="lifecycle@example.com"
    )

    # Plan with auto_close=True
    auto_plan = plan_repo.create_plan(
        session=db_session,
        name="Auto Close Plan",
        billing_period=BillingPeriod.DAILY,
        price=Decimal("100.00"),
        auto_close=True,
    )

    # Plan with auto_close=False
    manual_plan = plan_repo.create_plan(
        session=db_session,
        name="Manual Close Plan",
        billing_period=BillingPeriod.MONTHLY,
        price=Decimal("500.00"),
        auto_close=False,
    )

    prod = product_repo.create_product(
        session=db_session,
        name="Base App",
        sku="BASE-01",
        type=ProductType.SOFTWARE,
        sales_price=Decimal("100.00"),
    )

    db_session.commit()
    return {
        "term": term,
        "cust": cust,
        "auto_plan": auto_plan,
        "manual_plan": manual_plan,
        "prod": prod,
    }


def test_lifecycle_activation_and_auto_close_with_time_travel(lifecycle_setup, db_session: Session):
    from contextlib import contextmanager

    @contextmanager
    def session_factory():
        yield db_session

    # Base date: 2026-11-01 10:00:00 Asia/Kolkata
    base_time = datetime(2026, 11, 1, 10, 0, 0, tzinfo=ZoneInfo("Asia/Kolkata"))
    clock = FakeClock(base_time)
    service = LifecycleService(clock=clock, session_factory=session_factory, engine=test_engine)

    # 1. Create a confirmed subscription with start_date = 2026-11-02 (tomorrow)
    sub1_num = subscription_repo.generate_number(db_session)
    sub1 = subscription_repo.create(
        session=db_session,
        number=sub1_num,
        customer_id=lifecycle_setup["cust"].id,
        plan_id=lifecycle_setup["auto_plan"].id,
        start_date=date(2026, 11, 2),
        expiry_date=date(2026, 11, 5),
        payment_term_id=lifecycle_setup["term"].id,
    )
    sub1.status = SubscriptionStatus.CONFIRMED.value
    sub1.confirmed_at = clock.now()

    # 2. Create an active subscription on auto_plan with expiry_date = 2026-11-01 (today)
    sub2_num = subscription_repo.generate_number(db_session)
    sub2 = subscription_repo.create(
        session=db_session,
        number=sub2_num,
        customer_id=lifecycle_setup["cust"].id,
        plan_id=lifecycle_setup["auto_plan"].id,
        start_date=date(2026, 10, 25),
        expiry_date=date(2026, 11, 1),
        payment_term_id=lifecycle_setup["term"].id,
    )
    sub2.status = SubscriptionStatus.ACTIVE.value
    sub2.activated_at = clock.now() - timedelta(days=7)

    # 3. Create an active subscription on manual_plan with expiry_date = 2026-11-01 (today)
    sub3_num = subscription_repo.generate_number(db_session)
    sub3 = subscription_repo.create(
        session=db_session,
        number=sub3_num,
        customer_id=lifecycle_setup["cust"].id,
        plan_id=lifecycle_setup["manual_plan"].id,
        start_date=date(2026, 10, 25),
        expiry_date=date(2026, 11, 1),
        payment_term_id=lifecycle_setup["term"].id,
    )
    sub3.status = SubscriptionStatus.ACTIVE.value
    sub3.activated_at = clock.now() - timedelta(days=7)

    db_session.commit()

    # --- DAY 1 (2026-11-01): Run lifecycle ---
    # sub1: start_date is tomorrow -> should NOT activate
    # sub2: expiry_date is today -> should NOT close yet (auto-close is day AFTER expiry)
    res_day1 = service.run_lifecycle_jobs()
    assert res_day1["activated"] == 0
    assert res_day1["closed"] == 0

    # --- TIME TRAVEL: Advance clock to 2026-11-02 01:00:00 (Tomorrow shortly after midnight) ---
    clock.set_datetime(datetime(2026, 11, 2, 1, 0, 0, tzinfo=ZoneInfo("Asia/Kolkata")))

    # sub1 start_date is 2026-11-02 <= today -> Activates!
    # sub2 expiry_date was 2026-11-01 < today (auto_close plan) -> Auto-closes!
    # sub3 expiry_date was 2026-11-01 < today (manual_plan auto_close=False) -> Stays active (no-op)
    res_day2 = service.run_lifecycle_jobs()
    assert res_day2["activated"] == 1
    assert res_day2["closed"] == 1

    # Verify rows in DB
    db_session.expire_all()
    s1 = db_session.get(Subscription, sub1.id)
    assert s1.status == SubscriptionStatus.ACTIVE.value
    assert s1.activated_at is not None
    assert s1.next_billing_date == date(2026, 11, 2)

    s2 = db_session.get(Subscription, sub2.id)
    assert s2.status == SubscriptionStatus.CLOSED.value
    assert s2.close_reason == SubscriptionCloseReason.COMPLETED.value
    assert s2.closed_at is not None

    s3 = db_session.get(Subscription, sub3.id)
    assert s3.status == SubscriptionStatus.ACTIVE.value  # auto_close=False stays active!

    # --- IDEMPOTENCY: Run again on the exact same date ---
    res_repeat = service.run_lifecycle_jobs()
    assert res_repeat["activated"] == 0
    assert res_repeat["closed"] == 0


def test_business_timezone_boundary_condition(lifecycle_setup, db_session: Session):
    """
    Test UTC time late in the evening (20:00 UTC) that is ALREADY the next day
    in Asia/Kolkata (+5:30).
    For example: 2026-11-05 20:00:00 UTC == 2026-11-06 01:30:00 Asia/Kolkata.
    A subscription starting on 2026-11-06 MUST activate because business date is 2026-11-06.
    """
    utc_evening = datetime(2026, 11, 5, 20, 0, 0, tzinfo=UTC)
    clock = FakeClock(utc_evening)

    # In Asia/Kolkata, business date is 2026-11-06!
    assert clock.today() == date(2026, 11, 6)

    from contextlib import contextmanager

    @contextmanager
    def session_factory():
        yield db_session

    service = LifecycleService(clock=clock, session_factory=session_factory, engine=test_engine)

    sub_num = subscription_repo.generate_number(db_session)
    sub = subscription_repo.create(
        session=db_session,
        number=sub_num,
        customer_id=lifecycle_setup["cust"].id,
        plan_id=lifecycle_setup["auto_plan"].id,
        start_date=date(2026, 11, 6),
        expiry_date=date(2026, 11, 10),
        payment_term_id=lifecycle_setup["term"].id,
    )
    sub.status = SubscriptionStatus.CONFIRMED.value
    sub.confirmed_at = clock.now() - timedelta(days=1)
    db_session.commit()

    res = service.run_lifecycle_jobs()
    assert res["activated"] == 1

    db_session.expire_all()
    activated_sub = db_session.get(Subscription, sub.id)
    assert activated_sub.status == SubscriptionStatus.ACTIVE.value
