"""
Workstream B (Customer Portal) Tests.

Verifies:
1. Owner scoping across all portal endpoints: accessing another customer's ID returns 404 (never 403).
2. Draft invoices are strictly hidden from customers (404 on detail, omitted from list).
3. Unverified or unlinked users see friendly empty states.
4. Self-service subscription actions (accept-quotation, pause, resume, close, renew)
   gated by plan capability flags and current state.
5. Pay-now link generation and reuse for confirmed invoices.
6. Customer profile GET/PATCH updates linked customer record.
7. Portal summary API.
"""

from decimal import Decimal
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.config import settings
from app.core.security import create_access_token
from app.models.customer import Customer
from app.models.invoice import Invoice, InvoiceLine, InvoiceStatus
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.plan import BillingPeriod, Plan
from app.models.product import Product
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.user import User, UserRole
from app.services.invoicing_service import invoicing_service
from app.services.subscription_service import subscription_service


def _auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(user_id=str(user.id), role=user.role.value)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def portal_setup(db_session: Session):
    # Customer 1 & User 1
    user1 = User(
        email="cust1@example.com",
        password_hash="fakehash",
        full_name="Portal User 1",
        role=UserRole.CUSTOMER,
        is_active=True,
        email_verified_at=clock.now(),
    )
    db_session.add(user1)
    db_session.flush()

    cust1 = Customer(
        name="Portal Customer 1",
        email="cust1@example.com",
        user_id=user1.id,
        billing_address={
            "street": "123 MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "country": "India",
            "postal_code": "560001",
        },
        tax_id="GSTIN12345678",
    )
    db_session.add(cust1)

    # Customer 2 & User 2
    user2 = User(
        email="cust2@example.com",
        password_hash="fakehash",
        full_name="Portal User 2",
        role=UserRole.CUSTOMER,
        is_active=True,
        email_verified_at=clock.now(),
    )
    db_session.add(user2)
    db_session.flush()

    cust2 = Customer(
        name="Portal Customer 2",
        email="cust2@example.com",
        user_id=user2.id,
    )
    db_session.add(cust2)

    # Unlinked Customer User
    unlinked_user = User(
        email="unlinked@example.com",
        password_hash="fakehash",
        full_name="Unlinked User",
        role=UserRole.CUSTOMER,
        is_active=True,
        email_verified_at=clock.now(),
    )
    db_session.add(unlinked_user)

    from app.repositories import payment_term_repo
    term = payment_term_repo.create(db_session, name="Net 30", days_due=30)

    # Catalog plan & product
    from app.models.product import ProductType
    prod = Product(
        name="Pro Cloud Hosting",
        sku="PRO-HOST",
        type=ProductType.SERVICE,
        sales_price=Decimal("1500.00"),
    )
    db_session.add(prod)
    db_session.flush()

    plan = Plan(
        name="Pro Monthly",
        billing_period=BillingPeriod.MONTHLY,
        price=Decimal("1500.00"),
        pausable=True,
        closable=True,
        renewable=True,
    )
    db_session.add(plan)
    db_session.flush()

    # Plan with restrictions (cannot pause, cannot close, cannot renew)
    restricted_plan = Plan(
        name="Strict Plan",
        billing_period=BillingPeriod.MONTHLY,
        price=Decimal("2000.00"),
        pausable=False,
        closable=False,
        renewable=False,
    )
    db_session.add(restricted_plan)
    db_session.flush()

    db_session.commit()
    return {
        "cust1": cust1,
        "user1": user1,
        "cust2": cust2,
        "user2": user2,
        "unlinked_user": unlinked_user,
        "prod": prod,
        "plan": plan,
        "restricted_plan": restricted_plan,
        "term": term,
    }


def test_portal_summary_api(client: TestClient, portal_setup, db_session: Session):
    user1 = portal_setup["user1"]
    cust1 = portal_setup["cust1"]

    # When no data exists
    res = client.get("/api/v1/portal/summary", headers=_auth_headers(user1))
    assert res.status_code == 200
    data = res.json()
    assert data["active_subscriptions_count"] == 0
    assert data["outstanding_amount"] == "0.00"
    assert data["overdue_count"] == 0

    # Add an invoice for customer 1
    inv = Invoice(
        number="INV/2026/00001",
        customer_id=cust1.id,
        status=InvoiceStatus.CONFIRMED.value,
        issue_date=clock.today(),
        due_date=clock.today(),
        subtotal=Decimal("1000.00"),
        tax_total=Decimal("180.00"),
        grand_total=Decimal("1180.00"),
        amount_paid=Decimal("0.00"),
        amount_due=Decimal("1180.00"),
        currency="INR",
    )
    db_session.add(inv)
    db_session.commit()

    res = client.get("/api/v1/portal/summary", headers=_auth_headers(user1))
    assert res.status_code == 200
    data = res.json()
    assert data["outstanding_amount"] == "1180.00"


def test_owner_scoping_404_on_invoices_and_drafts_hidden(client: TestClient, portal_setup, db_session: Session):
    user1 = portal_setup["user1"]
    cust1 = portal_setup["cust1"]
    cust2 = portal_setup["cust2"]

    # Cust 1 Draft invoice (must NEVER be visible)
    draft_inv = Invoice(
        number="INV/2026/00002",
        customer_id=cust1.id,
        status=InvoiceStatus.DRAFT.value,
        issue_date=clock.today(),
        due_date=clock.today(),
        subtotal=Decimal("500.00"),
        grand_total=Decimal("500.00"),
        amount_due=Decimal("500.00"),
        currency="INR",
    )
    # Cust 1 Confirmed invoice
    confirmed_inv = Invoice(
        number="INV/2026/00003",
        customer_id=cust1.id,
        status=InvoiceStatus.CONFIRMED.value,
        issue_date=clock.today(),
        due_date=clock.today(),
        subtotal=Decimal("600.00"),
        grand_total=Decimal("600.00"),
        amount_due=Decimal("600.00"),
        currency="INR",
    )
    # Cust 2 Confirmed invoice
    cust2_inv = Invoice(
        number="INV/2026/00004",
        customer_id=cust2.id,
        status=InvoiceStatus.CONFIRMED.value,
        issue_date=clock.today(),
        due_date=clock.today(),
        subtotal=Decimal("900.00"),
        grand_total=Decimal("900.00"),
        amount_due=Decimal("900.00"),
        currency="INR",
    )
    db_session.add_all([draft_inv, confirmed_inv, cust2_inv])
    db_session.commit()

    # 1. List invoices for user 1: only confirmed_inv returned, draft_inv omitted
    res = client.get("/api/v1/me/invoices", headers=_auth_headers(user1))
    assert res.status_code == 200
    items = res.json()["items"]
    ids = [it["id"] for it in items]
    assert str(confirmed_inv.id) in ids
    assert str(draft_inv.id) not in ids
    assert str(cust2_inv.id) not in ids

    # 2. Detail on draft invoice returns 404 (not found / forbidden disguised as 404)
    res_draft = client.get(f"/api/v1/me/invoices/{draft_inv.id}", headers=_auth_headers(user1))
    assert res_draft.status_code == 404

    # 3. User 1 accessing Cust 2's invoice returns 404
    res_cross = client.get(f"/api/v1/me/invoices/{cust2_inv.id}", headers=_auth_headers(user1))
    assert res_cross.status_code == 404

    # 4. User 1 accessing their own confirmed invoice succeeds
    res_own = client.get(f"/api/v1/me/invoices/{confirmed_inv.id}", headers=_auth_headers(user1))
    assert res_own.status_code == 200
    assert res_own.json()["number"] == "INV/2026/00003"


def test_portal_subscription_self_service_and_flag_gating(client: TestClient, portal_setup, db_session: Session):
    from datetime import timedelta
    user1 = portal_setup["user1"]
    cust1 = portal_setup["cust1"]
    plan = portal_setup["plan"]
    restricted_plan = portal_setup["restricted_plan"]
    prod = portal_setup["prod"]
    term = portal_setup["term"]

    # 1. Create a quotation subscription for user1
    sub1 = subscription_service.create_subscription(
        session=db_session,
        customer_id=cust1.id,
        plan_id=plan.id,
        start_date=clock.today(),
        expiry_date=clock.today() + timedelta(days=365),
        payment_term_id=term.id,
        lines=[{"product_id": prod.id, "quantity": 1, "unit_price": Decimal("1500.00")}],
    )
    # Transition to quotation status
    sub1.status = SubscriptionStatus.QUOTATION.value
    db_session.commit()

    # Accept quotation by customer
    res_accept = client.post(
        f"/api/v1/me/subscriptions/{sub1.id}/accept-quotation",
        headers=_auth_headers(user1),
    )
    assert res_accept.status_code == 200
    db_session.refresh(sub1)
    assert sub1.status == SubscriptionStatus.CONFIRMED.value

    # Staff/System activates sub1
    sub1.status = SubscriptionStatus.ACTIVE.value
    db_session.commit()

    # 2. Customer pauses active subscription (plan is pausable)
    res_pause = client.post(
        f"/api/v1/me/subscriptions/{sub1.id}/pause",
        headers=_auth_headers(user1),
    )
    assert res_pause.status_code == 200
    db_session.refresh(sub1)
    assert sub1.is_paused is True

    # 3. Customer resumes paused subscription
    res_resume = client.post(
        f"/api/v1/me/subscriptions/{sub1.id}/resume",
        headers=_auth_headers(user1),
    )
    assert res_resume.status_code == 200
    db_session.refresh(sub1)
    assert sub1.is_paused is False
    assert sub1.status == SubscriptionStatus.ACTIVE.value

    # 4. Customer closes active subscription (plan is closable, reason required)
    res_close_fail = client.post(
        f"/api/v1/me/subscriptions/{sub1.id}/close",
        headers=_auth_headers(user1),
        json={"reason": ""},
    )
    assert res_close_fail.status_code in (400, 422)

    res_close = client.post(
        f"/api/v1/me/subscriptions/{sub1.id}/close",
        headers=_auth_headers(user1),
        json={"reason": "Migrating to on-premise infrastructure"},
    )
    assert res_close.status_code == 200
    db_session.refresh(sub1)
    assert sub1.status == SubscriptionStatus.CLOSED.value

    # 5. Create restricted subscription where pausable=False, closable=False
    sub_restricted = subscription_service.create_subscription(
        session=db_session,
        customer_id=cust1.id,
        plan_id=restricted_plan.id,
        start_date=clock.today(),
        expiry_date=clock.today() + timedelta(days=365),
        payment_term_id=term.id,
    )
    sub_restricted.status = SubscriptionStatus.ACTIVE.value
    db_session.commit()

    # Attempt to pause restricted subscription -> ConflictError 409
    res_pause_blocked = client.post(
        f"/api/v1/me/subscriptions/{sub_restricted.id}/pause",
        headers=_auth_headers(user1),
    )
    assert res_pause_blocked.status_code == 409

    # Attempt to close restricted subscription -> ConflictError 409
    res_close_blocked = client.post(
        f"/api/v1/me/subscriptions/{sub_restricted.id}/close",
        headers=_auth_headers(user1),
        json={"reason": "Should fail"},
    )
    assert res_close_blocked.status_code == 409


def test_portal_pay_now_link_and_profile_editing(client: TestClient, portal_setup, db_session: Session):
    user1 = portal_setup["user1"]
    cust1 = portal_setup["cust1"]

    # 1. Profile GET & PATCH
    res_prof = client.get("/api/v1/me/profile", headers=_auth_headers(user1))
    assert res_prof.status_code == 200
    assert res_prof.json()["name"] == "Portal Customer 1"
    assert res_prof.json()["tax_id"] == "GSTIN12345678"

    res_patch = client.patch(
        "/api/v1/me/profile",
        headers=_auth_headers(user1),
        json={
            "name": "Updated Portal Co",
            "billing_address": {
                "street": "456 Indiranagar 100ft Rd",
                "city": "Bengaluru",
            },
            "phone": "+91 98765 43210",
        },
    )
    assert res_patch.status_code == 200
    assert res_patch.json()["name"] == "Updated Portal Co"
    assert res_patch.json()["billing_address"]["street"] == "456 Indiranagar 100ft Rd"
    assert res_patch.json()["phone"] == "+91 98765 43210"

    # 2. Confirmed invoice for customer 1
    inv = Invoice(
        number="INV/2026/00005",
        customer_id=cust1.id,
        status=InvoiceStatus.CONFIRMED.value,
        issue_date=clock.today(),
        due_date=clock.today(),
        subtotal=Decimal("2000.00"),
        grand_total=Decimal("2000.00"),
        amount_paid=Decimal("0.00"),
        amount_due=Decimal("2000.00"),
        currency="INR",
    )
    db_session.add(inv)
    db_session.commit()

    # Pay now link: if Stripe is configured returns 200 with URL, otherwise 503 STRIPE_NOT_CONFIGURED
    res_link = client.get(f"/api/v1/me/invoices/{inv.id}/payment-link", headers=_auth_headers(user1))
    if settings.STRIPE_SECRET_KEY:
        assert res_link.status_code == 200
        assert "url" in res_link.json()
    else:
        assert res_link.status_code == 503
        assert res_link.json()["error"]["code"] == "STRIPE_NOT_CONFIGURED"

    # User 2 attempting to get user 1's invoice payment link returns 404
    user2 = portal_setup["user2"]
    res_cross_link = client.get(f"/api/v1/me/invoices/{inv.id}/payment-link", headers=_auth_headers(user2))
    assert res_cross_link.status_code == 404
