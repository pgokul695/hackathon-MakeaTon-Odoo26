import hashlib
import hmac
import json
import time
import uuid
from decimal import Decimal
from typing import Any

import stripe
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.config import settings
from app.core.errors import (
    ConflictError,
    NotFoundError,
    StripeNotConfiguredError,
    ValidationError,
)
from app.models.invoice import InvoiceStatus
from app.models.payment import (
    PaymentLink,
    PaymentMethod,
    PaymentReview,
)
from app.models.user import User
from app.repositories.audit_repo import audit_repo
from app.repositories.invoice_repo import invoice_repo
from app.repositories.payment_repo import payment_repo
from app.services.payment_service import payment_service


class StripeService:
    def is_configured(self) -> bool:
        return bool(settings.STRIPE_SECRET_KEY and settings.STRIPE_SECRET_KEY.strip())

    def _ensure_configured(self) -> None:
        if not self.is_configured():
            raise StripeNotConfiguredError()
        stripe.api_key = settings.STRIPE_SECRET_KEY

    def create_or_get_payment_link(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
    ) -> PaymentLink:
        """
        Creates or returns an active Stripe payment link for a confirmed invoice:
        - Confirmed invoices only.
        - If active link exists with matching current amount_due, returns it.
        - If active link exists with stale amount, deactivates it.
        - Creates Price and PaymentLink via Stripe API with idempotency key.
        - Saves link and updates invoice.payment_link_url.
        """
        self._ensure_configured()

        invoice = invoice_repo.get_by_id_locked(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        if invoice.status != InvoiceStatus.CONFIRMED.value:
            msg = (
                f"Payment links can only be created for CONFIRMED invoices. "
                f"Current status: '{invoice.status}'"
            )
            raise ConflictError(msg, code="INVOICE_NOT_CONFIRMED")

        if invoice.amount_due <= Decimal("0.00"):
            raise ConflictError("Invoice has no remaining balance due", code="INVOICE_ZERO_DUE")

        # Check existing active link
        active_link = invoice_repo.get_active_payment_link(db, invoice.id)
        if active_link:
            if active_link.amount == invoice.amount_due:
                # Return existing link
                invoice.payment_link_url = active_link.url
                db.flush()
                return active_link
            else:
                # Deactivate stale link
                invoice_repo.deactivate_active_links(
                    db=db,
                    invoice_id=invoice.id,
                    reason="Invoice balance changed; replacing link",
                    deactivated_at=clock.now(),
                )

        # Smallest currency unit (paise for INR, cents for USD)
        unit_amount = int(invoice.amount_due * 100)
        currency_code = invoice.currency.lower()
        idemp_suffix = f"{invoice.id}_{unit_amount}"

        try:
            price = stripe.Price.create(
                currency=currency_code,
                unit_amount=unit_amount,
                product_data={"name": f"Invoice {invoice.number}"},
                idempotency_key=f"price_{idemp_suffix}",
            )

            frontend_url = settings.FRONTEND_URL.rstrip("/")
            stripe_link = stripe.PaymentLink.create(
                line_items=[{"price": price.id, "quantity": 1}],
                metadata={
                    "invoice_id": str(invoice.id),
                    "invoice_number": invoice.number or "",
                },
                restrictions={"completed_sessions": {"limit": 1}},
                after_completion={
                    "type": "redirect",
                    "redirect": {"url": f"{frontend_url}/portal/invoices/{invoice.id}"},
                },
                idempotency_key=f"plink_{idemp_suffix}",
            )
        except stripe.StripeError as e:
            raise ConflictError(
                f"Stripe error: {e.user_message or str(e)}", code="STRIPE_ERROR"
            ) from e

        link_record = PaymentLink(
            invoice_id=invoice.id,
            stripe_price_id=price.id,
            stripe_payment_link_id=stripe_link.id,
            url=stripe_link.url,
            amount=invoice.amount_due,
            currency=invoice.currency,
            active=True,
            created_by=user_id,
        )
        db.add(link_record)
        invoice.payment_link_url = stripe_link.url

        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type="link_generated",
            actor_id=user_id,
            actor_type="staff" if user_id else "customer",
            details={"url": stripe_link.url, "amount": str(invoice.amount_due)},
        )

        audit_repo.log(
            db=db,
            user_id=user_id,
            action="payment_link.created",
            target_type="invoice",
            target_id=str(invoice.id),
            details={"url": stripe_link.url, "amount": str(invoice.amount_due)},
        )

        db.flush()
        return link_record

    def deactivate_payment_link(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
        reason: str = "Deactivated by user",
    ) -> None:
        """
        Deactivates active link for invoice.
        """
        invoice = invoice_repo.get_by_id_locked(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        invoice_repo.deactivate_active_links(
            db=db,
            invoice_id=invoice.id,
            reason=reason,
            deactivated_at=clock.now(),
        )
        invoice.payment_link_url = None

        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type="link_deactivated",
            actor_id=user_id,
            actor_type="staff" if user_id else "system",
            details={"reason": reason},
        )

        audit_repo.log(
            db=db,
            user_id=user_id,
            action="payment_link.deactivated",
            target_type="invoice",
            target_id=str(invoice.id),
            details={"reason": reason},
        )

        db.flush()

    def handle_webhook(
        self,
        db: Session,
        payload_bytes: bytes,
        sig_header: str | None,
    ) -> dict[str, Any]:
        """
        Verifies and processes incoming Stripe webhook:
        - Signature verified with STRIPE_WEBHOOK_SECRET.
        - Idempotency dedupe via stripe_events.
        - checkout.session.completed (when payment_status == paid)
          and checkout.session.async_payment_succeeded.
        - Matches invoice_id, currency, amount against current amount_due.
        - On match: records payment with method stripe (idempotency_key = event.id).
        - On mismatch/overpayment/invalid invoice: writes to payment_reviews, no payment recorded.
        - Always returns 200 for verified events.
        """
        webhook_secret = settings.STRIPE_WEBHOOK_SECRET
        if not webhook_secret:
            # If webhook secret is not set, raise 503
            raise StripeNotConfiguredError("STRIPE_WEBHOOK_SECRET is not configured")

        # Verify signature
        try:
            event = stripe.Webhook.construct_event(
                payload=payload_bytes,
                sig_header=sig_header,
                secret=webhook_secret,
            )
        except Exception as e:
            raise ValidationError(
                f"Invalid webhook signature: {e}", code="INVALID_SIGNATURE"
            ) from e

        event_id = event["id"]
        event_type = event["type"]

        # Deduplicate
        existing_event = payment_repo.get_stripe_event(db, event_id)
        if existing_event:
            return {"status": "already_processed", "outcome": existing_event.outcome}

        # Record receipt of event
        stripe_event = payment_repo.create_stripe_event(
            db=db,
            event_id=event_id,
            event_type=event_type,
            outcome="received",
        )

        # Only process paid checkout sessions
        if event_type in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
            session_obj = event["data"]["object"]
            session = session_obj.to_dict() if hasattr(session_obj, "to_dict") else dict(session_obj)
            payment_status = session.get("payment_status")

            if payment_status != "paid":
                stripe_event.outcome = "ignored"
                stripe_event.processed_at = clock.now()
                db.flush()
                return {"status": "ignored", "reason": f"payment_status is {payment_status}"}

            raw_meta = session.get("metadata") or {}
            metadata = raw_meta.to_dict() if hasattr(raw_meta, "to_dict") else dict(raw_meta)
            invoice_id_str = metadata.get("invoice_id")
            amount_total_paise = session.get("amount_total")
            currency = (session.get("currency") or "").upper()

            amount_paid = (
                Decimal(str(amount_total_paise)) / Decimal("100")
                if amount_total_paise is not None
                else Decimal("0.00")
            )

            # Check invoice
            invoice = None
            if invoice_id_str:
                try:
                    inv_uuid = uuid.UUID(invoice_id_str)
                    invoice = invoice_repo.get_by_id_locked(db, inv_uuid)
                except (ValueError, TypeError):
                    invoice = None

            # Validation checks
            mismatch_reason = None
            if not invoice:
                mismatch_reason = "Invoice not found or invalid UUID in metadata"
            elif invoice.status != InvoiceStatus.CONFIRMED.value:
                mismatch_reason = f"Invoice status is '{invoice.status}', expected 'confirmed'"
            elif currency and currency != invoice.currency.upper():
                mismatch_reason = (
                    f"Currency mismatch: expected {invoice.currency}, received {currency}"
                )
            elif amount_paid > invoice.amount_due:
                mismatch_reason = (
                    f"Overpayment: received {amount_paid}, amount_due is {invoice.amount_due}"
                )
            elif amount_paid <= Decimal("0.00"):
                mismatch_reason = "Payment amount is zero or negative"

            if mismatch_reason:
                # Log to payment_reviews
                payment_repo.create_payment_review(
                    db=db,
                    reason=mismatch_reason,
                    stripe_event_id=event_id,
                    invoice_id=invoice.id if invoice else None,
                    details={
                        "event_id": event_id,
                        "session_id": session.get("id"),
                        "amount_received": str(amount_paid),
                        "currency": currency,
                        "metadata": metadata,
                        "reason": mismatch_reason,
                    },
                )
                stripe_event.outcome = "review_required"
                stripe_event.processed_at = clock.now()
                db.flush()
                return {"status": "review_required", "reason": mismatch_reason}

            # Valid match: record payment atomically
            try:
                payment_service.record_payment(
                    db=db,
                    invoice_id=invoice.id,
                    amount=amount_paid,
                    method=PaymentMethod.STRIPE,
                    payment_date=clock.today(),
                    reference=session.get("id"),
                    note="Paid via Stripe Checkout",
                    idempotency_key=event_id,
                    stripe_checkout_session_id=session.get("id"),
                    stripe_payment_intent_id=session.get("payment_intent"),
                    actor_type="webhook",
                )
                stripe_event.outcome = "succeeded"
                stripe_event.processed_at = clock.now()
                db.flush()
                return {"status": "succeeded", "invoice_id": str(invoice.id)}
            except Exception as e:
                # Any processing error: log to review instead of throwing 500
                payment_repo.create_payment_review(
                    db=db,
                    reason=f"Processing error: {e}",
                    stripe_event_id=event_id,
                    invoice_id=invoice.id if invoice else None,
                    details={"error": str(e), "session_id": session.get("id")},
                )
                stripe_event.outcome = "failed"
                stripe_event.processed_at = clock.now()
                db.flush()
                return {"status": "failed", "error": str(e)}

        stripe_event.outcome = "ignored"
        stripe_event.processed_at = clock.now()
        db.flush()
        return {"status": "ignored", "event_type": event_type}

    def resolve_payment_review(
        self,
        db: Session,
        review_id: uuid.UUID,
        user: User,
        resolution_note: str,
    ) -> PaymentReview:
        review = payment_repo.get_payment_review(db, review_id)
        if not review:
            raise NotFoundError(f"Payment review {review_id} not found")

        review.status = "resolved"
        review.resolved_by = user.id
        review.resolution_note = resolution_note
        review.resolved_at = clock.now()

        audit_repo.log(
            db=db,
            user_id=user.id,
            action="payment_review.resolved",
            target_type="payment_review",
            target_id=str(review.id),
            details={"resolution_note": resolution_note},
        )
        db.flush()
        return review

    def simulate_payment(
        self,
        db: Session,
        invoice_id: uuid.UUID,
    ) -> dict[str, Any]:
        """
        Simulates a Stripe payment for an invoice (for CLI demos and testing).
        Generates a valid signed checkout.session.completed event and processes it.
        """
        invoice = invoice_repo.get_by_id(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        amount_paise = int(invoice.amount_due * 100)
        event_id = f"evt_sim_{uuid.uuid4().hex[:16]}"
        session_id = f"cs_test_{uuid.uuid4().hex[:16]}"

        payload = {
            "id": event_id,
            "object": "event",
            "api_version": "2023-10-16",
            "created": int(time.time()),
            "type": "checkout.session.completed",
            "data": {
                "object": {
                    "id": session_id,
                    "object": "checkout.session",
                    "amount_total": amount_paise,
                    "currency": invoice.currency.lower(),
                    "payment_status": "paid",
                    "payment_intent": f"pi_{uuid.uuid4().hex[:16]}",
                    "metadata": {
                        "invoice_id": str(invoice.id),
                        "invoice_number": invoice.number or "",
                    },
                }
            },
        }

        payload_bytes = json.dumps(payload).encode("utf-8")
        timestamp = int(time.time())
        secret = settings.STRIPE_WEBHOOK_SECRET or "whsec_test_simulation"

        # Compute valid stripe signature
        signed_payload = f"{timestamp}.".encode() + payload_bytes
        signature = hmac.new(
            secret.encode("utf-8"),
            signed_payload,
            hashlib.sha256,
        ).hexdigest()
        sig_header = f"t={timestamp},v1={signature}"

        # If webhook secret not set in settings, temporarily set it for simulation
        orig_secret = settings.STRIPE_WEBHOOK_SECRET
        if not orig_secret:
            settings.STRIPE_WEBHOOK_SECRET = secret

        try:
            result = self.handle_webhook(db, payload_bytes, sig_header)
        finally:
            if not orig_secret:
                settings.STRIPE_WEBHOOK_SECRET = ""

        return result


stripe_service = StripeService()
