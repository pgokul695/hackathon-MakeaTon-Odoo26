import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.config import settings
from app.models.customer import Customer
from app.models.invoice import Invoice, InvoiceLine, InvoiceStatus
from app.models.payment import Payment, PaymentMethod, PaymentReview, PaymentStatus
from app.models.payment_term import PaymentTerm
from app.models.user import User, UserRole
from app.repositories.invoice_repo import invoice_repo
from app.repositories.outbox_repo import outbox_repo
from app.repositories.payment_repo import payment_repo
from app.services.invoicing_service import invoicing_service
from app.services.payment_service import payment_service
from app.services.stripe_service import stripe_service


@pytest.fixture
def test_setup(db_session: Session):
    # Customer
    cust = Customer(
        name="Acme Corp",
        email="billing@acme.com",
        company_name="Acme Corporation",
    )
    db_session.add(cust)

    # Admin user
    admin = User(
        email="admin@brightloop.test",
        password_hash="test_hash",
        full_name="Admin User",
        role=UserRole.ADMIN,
        is_active=True,
    )
    # Staff user
    staff = User(
        email="staff@brightloop.test",
        password_hash="test_hash",
        full_name="Staff User",
        role=UserRole.STAFF,
        is_active=True,
    )
    db_session.add_all([admin, staff])
    db_session.flush()

    # Draft invoice
    today = clock.today()
    inv = Invoice(
        customer_id=cust.id,
        status=InvoiceStatus.DRAFT.value,
        issue_date=today,
        due_date=today + timedelta(days=15),
        subtotal=Decimal("1000.00"),
        grand_total=Decimal("1000.00"),
        amount_paid=Decimal("0.00"),
        amount_due=Decimal("1000.00"),
        currency="INR",
        customer_name=cust.name,
        customer_email=cust.email,
    )
    db_session.add(inv)
    db_session.flush()

    line = InvoiceLine(
        invoice_id=inv.id,
        description="Standard Cloud Plan",
        quantity=Decimal("1.00"),
        unit_price=Decimal("1000.00"),
        subtotal=Decimal("1000.00"),
        total_amount=Decimal("1000.00"),
        position=0,
    )
    db_session.add(line)
    db_session.commit()

    return {"customer": cust, "admin": admin, "staff": staff, "invoice": inv}


def test_payment_on_draft_invoice_rejected(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]

    with pytest.raises(Exception) as exc_info:
        payment_service.record_payment(
            db=db_session,
            invoice_id=inv.id,
            amount=Decimal("500.00"),
            method=PaymentMethod.BANK_TRANSFER,
            payment_date=clock.today(),
            recorded_by=staff.id,
        )
    assert "INVOICE_NOT_CONFIRMED" in str(exc_info.value)


def test_payment_overpayment_rejected(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]

    # Confirm invoice first
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)
    assert inv.status == InvoiceStatus.CONFIRMED.value
    assert inv.amount_due == Decimal("1000.00")

    # Attempt over-payment (1200 > 1000)
    with pytest.raises(Exception) as exc_info:
        payment_service.record_payment(
            db=db_session,
            invoice_id=inv.id,
            amount=Decimal("1200.00"),
            method=PaymentMethod.CARD,
            payment_date=clock.today(),
            recorded_by=staff.id,
        )
    assert "OVERPAYMENT" in str(exc_info.value)


def test_partial_payment_and_final_payment(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)

    # 1. Partial payment: 400
    p1 = payment_service.record_payment(
        db=db_session,
        invoice_id=inv.id,
        amount=Decimal("400.00"),
        method=PaymentMethod.UPI,
        payment_date=clock.today(),
        reference="UPI-12345",
        recorded_by=staff.id,
    )
    db_session.refresh(inv)
    assert p1.status == PaymentStatus.SUCCEEDED.value
    assert inv.amount_paid == Decimal("400.00")
    assert inv.amount_due == Decimal("600.00")
    assert inv.status == InvoiceStatus.CONFIRMED.value  # partially paid stays Confirmed
    assert inv.paid_at is None

    # Check receipt email was queued in outbox
    outbox = (
        db_session.query(outbox_repo.model)
        .filter_by(reference_type="payment", reference_id=p1.id)
        .first()
    )
    assert outbox is not None
    assert outbox.template == "payment_receipt"
    assert "400.00" in outbox.payload["amount"]

    # 2. Final payment: 600
    p2 = payment_service.record_payment(
        db=db_session,
        invoice_id=inv.id,
        amount=Decimal("600.00"),
        method=PaymentMethod.BANK_TRANSFER,
        payment_date=clock.today(),
        reference="NEFT-9988",
        recorded_by=staff.id,
    )
    db_session.refresh(inv)
    assert inv.amount_paid == Decimal("1000.00")
    assert inv.amount_due == Decimal("0.00")
    assert inv.status == InvoiceStatus.PAID.value  # flips to Paid exactly when amount_due hits 0
    assert inv.paid_at is not None


def test_cancelling_partially_paid_invoice_blocked(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)

    payment_service.record_payment(
        db=db_session,
        invoice_id=inv.id,
        amount=Decimal("200.00"),
        method=PaymentMethod.CASH,
        payment_date=clock.today(),
        recorded_by=staff.id,
    )

    with pytest.raises(Exception) as exc_info:
        invoicing_service.cancel_invoice(
            db=db_session,
            invoice_id=inv.id,
            reason="Mistake",
            user_id=staff.id,
        )
    assert "INVOICE_HAS_PAYMENTS" in str(exc_info.value)


def test_idempotency_key_replay(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)

    key = f"idemp_{uuid.uuid4().hex}"
    p1 = payment_service.record_payment(
        db=db_session,
        invoice_id=inv.id,
        amount=Decimal("300.00"),
        method=PaymentMethod.CARD,
        payment_date=clock.today(),
        idempotency_key=key,
        recorded_by=staff.id,
    )

    # Replay with identical key
    p2 = payment_service.record_payment(
        db=db_session,
        invoice_id=inv.id,
        amount=Decimal("300.00"),
        method=PaymentMethod.CARD,
        payment_date=clock.today(),
        idempotency_key=key,
        recorded_by=staff.id,
    )

    assert p1.id == p2.id
    db_session.refresh(inv)
    assert inv.amount_paid == Decimal("300.00")  # no duplicate debit!


def test_admin_only_void_payment(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]
    admin = test_setup["admin"]
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)

    # Pay in full
    p = payment_service.record_payment(
        db=db_session,
        invoice_id=inv.id,
        amount=Decimal("1000.00"),
        method=PaymentMethod.STRIPE,
        payment_date=clock.today(),
        recorded_by=staff.id,
    )
    db_session.refresh(inv)
    assert inv.status == InvoiceStatus.PAID.value

    # Staff attempt to void -> blocked (403 ADMIN_REQUIRED)
    with pytest.raises(Exception) as exc_info:
        payment_service.void_payment(
            db=db_session,
            payment_id=p.id,
            admin_user=staff,
            void_reason="Cheque bounced",
        )
    assert "ADMIN_REQUIRED" in str(exc_info.value)

    # Admin voids with reason
    voided = payment_service.void_payment(
        db=db_session,
        payment_id=p.id,
        admin_user=admin,
        void_reason="Disputed chargeback",
    )
    assert voided.status == PaymentStatus.VOIDED.value
    assert voided.voided_by == admin.id
    assert voided.void_reason == "Disputed chargeback"

    db_session.refresh(inv)
    assert inv.status == InvoiceStatus.CONFIRMED.value  # reverts back to Confirmed
    assert inv.paid_at is None
    assert inv.amount_paid == Decimal("0.00")
    assert inv.amount_due == Decimal("1000.00")


def test_stripe_unconfigured_behavior(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)

    orig_key = settings.STRIPE_SECRET_KEY
    settings.STRIPE_SECRET_KEY = ""
    try:
        with pytest.raises(Exception) as exc_info:
            stripe_service.create_or_get_payment_link(db_session, inv.id, user_id=staff.id)
        assert "STRIPE_NOT_CONFIGURED" in str(exc_info.value)
    finally:
        settings.STRIPE_SECRET_KEY = orig_key


def test_stripe_simulation_and_webhook_handling(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)

    # Run simulate-payment helper
    result = stripe_service.simulate_payment(db_session, inv.id)
    assert result["status"] == "succeeded"

    db_session.refresh(inv)
    assert inv.status == InvoiceStatus.PAID.value
    assert inv.amount_due == Decimal("0.00")

    # Replay simulation: should be deduplicated via stripe_events and not create another payment
    replay_result = stripe_service.simulate_payment(db_session, inv.id)
    # The new simulation has its own evt_id, but the invoice is now Paid so it creates a review row!
    assert replay_result["status"] in ("already_processed", "review_required")


def test_stripe_webhook_mismatch_creates_payment_review(db_session: Session, test_setup: dict):
    inv = test_setup["invoice"]
    staff = test_setup["staff"]
    invoicing_service.confirm_invoice(db_session, inv.id, user_id=staff.id)

    # Fake webhook event with amount mismatch (e.g. 5000 paise = 50 INR instead of 1000 INR)
    fake_payload = {
        "id": f"evt_mismatch_{uuid.uuid4().hex[:12]}",
        "object": "event",
        "type": "checkout.session.completed",
        "data": {
            "object": {
                "id": "cs_mismatch",
                "payment_status": "paid",
                "amount_total": 5000,
                "currency": "usd",  # Currency mismatch (USD vs INR)!
                "metadata": {"invoice_id": str(inv.id)},
            }
        },
    }
    import json
    import time
    import hmac
    import hashlib

    secret = "whsec_test_secret"
    orig_secret = settings.STRIPE_WEBHOOK_SECRET
    settings.STRIPE_WEBHOOK_SECRET = secret

    payload_bytes = json.dumps(fake_payload).encode()
    ts = int(time.time())
    sig = hmac.new(secret.encode(), f"{ts}.".encode() + payload_bytes, hashlib.sha256).hexdigest()
    sig_header = f"t={ts},v1={sig}"

    try:
        res = stripe_service.handle_webhook(db_session, payload_bytes, sig_header)
        assert res["status"] == "review_required"

        # Verify payment_reviews row created and NO payment recorded
        review = (
            db_session.query(PaymentReview)
            .filter_by(stripe_event_id=fake_payload["id"])
            .first()
        )
        assert review is not None
        assert review.status == "open"
        assert "Currency mismatch" in review.reason

        db_session.refresh(inv)
        assert inv.amount_paid == Decimal("0.00")  # recorded nothing!
    finally:
        settings.STRIPE_WEBHOOK_SECRET = orig_secret
