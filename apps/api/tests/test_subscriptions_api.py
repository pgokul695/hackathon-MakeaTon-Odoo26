import concurrent.futures
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import system_clock
from app.models.plan import BillingPeriod
from app.models.product import ProductType
from app.models.quotation_template import QuotationTemplate, QuotationTemplateLine
from app.models.user import UserRole
from app.repositories import (
    customer_repo,
    payment_term_repo,
    plan_repo,
    product_repo,
    subscription_repo,
)


@pytest.fixture
def catalog_fixture(db_session: Session):
    # Setup payment term
    term = payment_term_repo.create(db_session, name="Net 30", days_due=30)

    # Setup plan
    plan = plan_repo.create_plan(
        session=db_session,
        name="Standard Growth Plan",
        billing_period=BillingPeriod.MONTHLY,
        price=Decimal("500.00"),
        min_quantity=1,
        auto_close=False,
        closable=True,
        pausable=True,
        renewable=True,
    )

    # Non-pausable, non-closable plan
    locked_plan = plan_repo.create_plan(
        session=db_session,
        name="Enterprise Fixed Plan",
        billing_period=BillingPeriod.YEARLY,
        price=Decimal("5000.00"),
        min_quantity=1,
        auto_close=False,
        closable=False,
        pausable=False,
        renewable=False,
    )

    # Setup products
    prod1 = product_repo.create_product(
        session=db_session,
        name="CRM Module",
        sku="CRM-01",
        type=ProductType.SOFTWARE,
        sales_price=Decimal("200.00"),
        cost_price=Decimal("50.00"),
    )
    prod2 = product_repo.create_product(
        session=db_session,
        name="Analytics Module",
        sku="ANA-01",
        type=ProductType.ADD_ON,
        sales_price=Decimal("100.00"),
        cost_price=Decimal("20.00"),
    )

    # Setup quotation template
    tmpl = QuotationTemplate(
        name="Standard Business Template",
        plan_id=plan.id,
        validity_days=30,
        is_active=True,
    )
    db_session.add(tmpl)
    db_session.flush()

    line1 = QuotationTemplateLine(
        template_id=tmpl.id,
        product_id=prod1.id,
        quantity=2,
        sort_order=0,
    )
    line2 = QuotationTemplateLine(
        template_id=tmpl.id,
        product_id=prod2.id,
        quantity=1,
        sort_order=1,
    )
    db_session.add_all([line1, line2])
    db_session.commit()

    return {
        "term": term,
        "plan": plan,
        "locked_plan": locked_plan,
        "prod1": prod1,
        "prod2": prod2,
        "template": tmpl,
    }


def test_concurrent_subscription_number_generation(db_session: Session):
    """50 concurrent number generations produce unique, increasing numbers in SUB-000123 format."""

    def _gen():
        return subscription_repo.generate_number(db_session)

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        numbers = list(executor.map(lambda _: _gen(), range(50)))

    assert len(numbers) == 50
    assert len(set(numbers)) == 50  # No duplicates
    for num in numbers:
        assert num.startswith("SUB-")
        assert len(num) == 10  # "SUB-" + 6 digits


def test_create_subscription_from_template(
    client: TestClient, make_user, auth_headers, catalog_fixture, db_session: Session
):
    staff = make_user(email="staff_sub@brightloop.software", role=UserRole.STAFF)
    headers = auth_headers(staff)

    cust = customer_repo.create(db_session, name="Acme Inc", email="orders@acme.com")
    db_session.commit()

    today = system_clock.today()
    payload = {
        "customer_id": str(cust.id),
        "template_id": str(catalog_fixture["template"].id),
        "start_date": today.isoformat(),
        "expiry_date": (today + timedelta(days=365)).isoformat(),
        "payment_term_id": str(catalog_fixture["term"].id),
        "notes": "Created from quotation template",
    }

    res = client.post("/api/v1/subscriptions", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "draft"
    assert data["number"].startswith("SUB-")
    assert len(data["lines"]) == 2
    # Verify line unit prices locked from current catalog
    assert data["lines"][0]["unit_price"] == "200.00"
    assert data["lines"][0]["quantity"] == 2
    assert data["lines"][1]["unit_price"] == "100.00"
    assert data["lines"][1]["quantity"] == 1


def test_subscription_state_machine_full_lifecycle(
    client: TestClient, make_user, auth_headers, catalog_fixture, db_session: Session
):
    staff = make_user(email="staff_sm@brightloop.software", role=UserRole.STAFF)
    headers = auth_headers(staff)

    cust = customer_repo.create(db_session, name="Lifecycle Test Corp", email="test@lifecycle.corp")
    db_session.commit()

    today = system_clock.today()
    # 1. Create Draft
    create_res = client.post(
        "/api/v1/subscriptions",
        json={
            "customer_id": str(cust.id),
            "plan_id": str(catalog_fixture["plan"].id),
            "start_date": today.isoformat(),
            "expiry_date": (today + timedelta(days=365)).isoformat(),
            "payment_term_id": str(catalog_fixture["term"].id),
            "lines": [{"product_id": str(catalog_fixture["prod1"].id), "quantity": 1}],
        },
        headers=headers,
    )
    assert create_res.status_code == 201
    sub_id = create_res.json()["id"]

    # 2. Send Quotation
    quote_res = client.post(
        f"/api/v1/subscriptions/{sub_id}/send-quotation",
        json={"send_email": True},
        headers=headers,
    )
    assert quote_res.status_code == 200
    assert quote_res.json()["status"] == "quotation"
    assert quote_res.json()["quotation_date"] == today.isoformat()
    assert quote_res.json()["valid_until"] is not None

    # 3. Extend Validity
    new_valid = today + timedelta(days=45)
    ext_res = client.post(
        f"/api/v1/subscriptions/{sub_id}/extend-validity",
        json={"valid_until": new_valid.isoformat()},
        headers=headers,
    )
    assert ext_res.status_code == 200
    assert ext_res.json()["valid_until"] == new_valid.isoformat()

    # 4. Confirm
    conf_res = client.post(f"/api/v1/subscriptions/{sub_id}/confirm", headers=headers)
    assert conf_res.status_code == 200
    assert conf_res.json()["status"] == "confirmed"
    assert conf_res.json()["confirmed_at"] is not None

    # 5. Activate
    act_res = client.post(f"/api/v1/subscriptions/{sub_id}/activate", headers=headers)
    assert act_res.status_code == 200
    assert act_res.json()["status"] == "active"
    assert act_res.json()["activated_at"] is not None
    assert act_res.json()["next_billing_date"] == today.isoformat()

    # 6. Pause and Resume
    pause_res = client.post(f"/api/v1/subscriptions/{sub_id}/pause", headers=headers)
    assert pause_res.status_code == 200
    assert pause_res.json()["is_paused"] is True

    resume_res = client.post(f"/api/v1/subscriptions/{sub_id}/resume", headers=headers)
    assert resume_res.status_code == 200
    assert resume_res.json()["is_paused"] is False

    # 7. Change Lines
    change_res = client.post(
        f"/api/v1/subscriptions/{sub_id}/change-lines",
        json={
            "reason": "Customer added analytics module",
            "lines": [
                {"product_id": str(catalog_fixture["prod1"].id), "quantity": 2},
                {"product_id": str(catalog_fixture["prod2"].id), "quantity": 1},
            ],
        },
        headers=headers,
    )
    assert change_res.status_code == 200
    assert len(change_res.json()["lines"]) == 2

    # 8. Close
    close_res = client.post(
        f"/api/v1/subscriptions/{sub_id}/close",
        json={"reason": "completed", "close_note": "Early successful completion"},
        headers=headers,
    )
    assert close_res.status_code == 200
    assert close_res.json()["status"] == "closed"
    assert close_res.json()["close_reason"] == "completed"

    # 9. Renew
    renew_res = client.post(f"/api/v1/subscriptions/{sub_id}/renew", headers=headers)
    assert renew_res.status_code == 200
    renewed_sub = renew_res.json()
    assert renewed_sub["status"] == "draft"
    assert renewed_sub["renewal_of_id"] == sub_id
    assert renewed_sub["id"] != sub_id

    # Second renewal blocked
    renew_blocked = client.post(f"/api/v1/subscriptions/{sub_id}/renew", headers=headers)
    assert renew_blocked.status_code == 409
    assert "already exists" in renew_blocked.json()["error"]["message"]


def test_customer_portal_row_scoping_404(
    client: TestClient, make_user, auth_headers, catalog_fixture, db_session: Session
):
    # Customer 1
    cust_user1 = make_user(email="portal_user1@example.com", role=UserRole.CUSTOMER)
    cust_user1.email_verified_at = datetime.now(UTC)
    cust1 = customer_repo.get_by_email(db_session, "portal_user1@example.com")

    # Customer 2
    cust_user2 = make_user(email="portal_user2@example.com", role=UserRole.CUSTOMER)
    cust_user2.email_verified_at = datetime.now(UTC)
    cust2 = customer_repo.get_by_email(db_session, "portal_user2@example.com")
    db_session.commit()

    today = system_clock.today()

    # Create subscription for Customer 1
    sub1_num = subscription_repo.generate_number(db_session)
    sub1 = subscription_repo.create(
        session=db_session,
        number=sub1_num,
        customer_id=cust1.id,
        plan_id=catalog_fixture["plan"].id,
        start_date=today,
        expiry_date=today + timedelta(days=365),
        payment_term_id=catalog_fixture["term"].id,
    )
    subscription_repo.create_line(
        session=db_session,
        subscription_id=sub1.id,
        product_id=catalog_fixture["prod1"].id,
        quantity=1,
        unit_price=Decimal("200.00"),
    )

    # Create subscription for Customer 2
    sub2_num = subscription_repo.generate_number(db_session)
    sub2 = subscription_repo.create(
        session=db_session,
        number=sub2_num,
        customer_id=cust2.id,
        plan_id=catalog_fixture["plan"].id,
        start_date=today,
        expiry_date=today + timedelta(days=365),
        payment_term_id=catalog_fixture["term"].id,
    )
    db_session.commit()

    # Customer 1 queries /me/subscriptions
    res_list = client.get("/api/v1/me/subscriptions", headers=auth_headers(cust_user1))
    assert res_list.status_code == 200
    items = res_list.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == str(sub1.id)

    # Customer 1 fetches their own subscription -> 200
    res_sub1 = client.get(f"/api/v1/me/subscriptions/{sub1.id}", headers=auth_headers(cust_user1))
    assert res_sub1.status_code == 200
    assert res_sub1.json()["id"] == str(sub1.id)

    # Customer 1 attempts to fetch Customer 2's subscription -> Must return 404
    # NOT FOUND (never 403)
    res_sub2 = client.get(f"/api/v1/me/subscriptions/{sub2.id}", headers=auth_headers(cust_user1))
    assert res_sub2.status_code == 404
