import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from app.models.invoice import InvoiceStatus
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.user import User, UserRole
from app.repositories.audit_repo import audit_repo
from app.repositories.invoice_repo import invoice_repo
from app.repositories.outbox_repo import outbox_repo
from app.repositories.payment_repo import payment_repo


class PaymentService:
    def record_payment(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        amount: Decimal,
        method: PaymentMethod | str,
        payment_date: date,
        reference: str | None = None,
        note: str | None = None,
        recorded_by: uuid.UUID | None = None,
        idempotency_key: str | None = None,
        stripe_checkout_session_id: str | None = None,
        stripe_payment_intent_id: str | None = None,
        stripe_charge_id: str | None = None,
        actor_type: str = "staff",
    ) -> Payment:
        """
        Records a manual or automated (Stripe webhook) payment:
        1. Checks idempotency_key: if exists, returns original payment.
        2. Locks invoice FOR UPDATE.
        3. Validates status is CONFIRMED (Draft/Cancelled/Paid -> 409).
        4. Validates amount > 0 and amount <= invoice.amount_due (over-payment -> 409 OVERPAYMENT).
        5. Validates payment_date is not in the future (business-local).
        6. Inserts payment.
        7. Atomically updates invoice.amount_paid and invoice.amount_due.
           If amount_due == 0: status becomes PAID, paid_at set.
           Deactivates active payment links due to balance change.
        8. Writes invoice_events, audit_log, and enqueues receipt email.
        """
        # 1. Idempotency check
        if idempotency_key and idempotency_key.strip():
            existing = payment_repo.get_by_idempotency_key(db, idempotency_key.strip())
            if existing:
                return existing

        # 2. Lock invoice row
        invoice = invoice_repo.get_by_id_locked(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        # 3. Status validation
        if invoice.status != InvoiceStatus.CONFIRMED.value:
            if invoice.status == InvoiceStatus.PAID.value:
                raise ConflictError(
                    "Invoice is already fully paid",
                    code="INVOICE_ALREADY_PAID",
                )
            if invoice.status == InvoiceStatus.CANCELLED.value:
                raise ConflictError(
                    "Cannot record payment for a cancelled invoice",
                    code="INVOICE_CANCELLED",
                )
            msg = (
                f"Payments can only be recorded on CONFIRMED invoices. "
                f"Current status: '{invoice.status}'"
            )
            raise ConflictError(msg, code="INVOICE_NOT_CONFIRMED")

        # 4. Amount validation
        if amount <= Decimal("0.00"):
            raise ValidationError("Payment amount must be greater than zero", code="INVALID_AMOUNT")

        if amount > invoice.amount_due:
            raise ConflictError(
                f"Payment amount ({amount}) exceeds amount due ({invoice.amount_due})",
                code="OVERPAYMENT",
            )

        # 5. Date validation (cannot be in the future relative to business time)
        today = clock.today()
        if payment_date > today:
            raise ValidationError(
                f"Payment date ({payment_date}) cannot be in the future (today is {today})",
                code="PAYMENT_DATE_FUTURE",
            )

        # 6. Create payment row
        method_str = method.value if isinstance(method, PaymentMethod) else str(method)
        payment = Payment(
            invoice_id=invoice.id,
            customer_id=invoice.customer_id,
            method=method_str,
            amount=amount,
            payment_date=payment_date,
            reference=reference,
            note=note,
            status=PaymentStatus.SUCCEEDED.value,
            recorded_by=recorded_by,
            idempotency_key=idempotency_key.strip() if idempotency_key else None,
            stripe_checkout_session_id=stripe_checkout_session_id,
            stripe_payment_intent_id=stripe_payment_intent_id,
            stripe_charge_id=stripe_charge_id,
        )
        db.add(payment)

        # 7. Atomically adjust invoice
        prev_paid = invoice.amount_paid
        prev_due = invoice.amount_due
        invoice.amount_paid = prev_paid + amount
        invoice.amount_due = prev_due - amount

        now = clock.now()
        is_fully_paid = invoice.amount_due == Decimal("0.00")

        # Deactivate any active payment link since remaining balance changed
        invoice_repo.deactivate_active_links(
            db=db,
            invoice_id=invoice.id,
            reason="Invoice balance changed due to recorded payment",
            deactivated_at=now,
        )
        invoice.payment_link_url = None

        if is_fully_paid:
            invoice.status = InvoiceStatus.PAID.value
            invoice.paid_at = now
            event_type = "paid"
        else:
            event_type = "payment_recorded"

        # 8. Events, audit log, and receipt email
        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type=event_type,
            actor_id=recorded_by,
            actor_type=actor_type,
            from_status=InvoiceStatus.CONFIRMED.value,
            to_status=invoice.status,
            details={
                "payment_id": str(payment.id),
                "amount": str(amount),
                "method": method_str,
                "amount_due": str(invoice.amount_due),
                "reference": reference,
            },
        )

        audit_repo.log(
            db=db,
            user_id=recorded_by,
            action=f"payment.{event_type}",
            target_type="invoice",
            target_id=str(invoice.id),
            details={
                "payment_id": str(payment.id),
                "amount": str(amount),
                "method": method_str,
                "invoice_number": invoice.number,
                "status": invoice.status,
            },
        )

        # Enqueue receipt email if customer has email
        if invoice.customer_email:
            receipt_payload = {
                "invoice_number": invoice.number,
                "customer_name": invoice.customer_name or "Valued Customer",
                "payment_date": str(payment_date),
                "method": method_str.upper().replace("_", " "),
                "amount": f"{amount:.2f}",
                "remaining_balance": f"{invoice.amount_due:.2f}",
                "currency": invoice.currency,
                "is_fully_paid": is_fully_paid,
                "reference": reference or "N/A",
            }
            subj = (
                f"Receipt for payment of {invoice.currency} {amount:.2f} (Invoice {invoice.number})"
            )
            outbox_repo.enqueue(
                db=db,
                to_email=invoice.customer_email,
                template="payment_receipt",
                subject=subj,
                payload=receipt_payload,
                reference_type="payment",
                reference_id=payment.id,
            )

        db.flush()
        return payment

    def void_payment(
        self,
        db: Session,
        payment_id: uuid.UUID,
        admin_user: User,
        void_reason: str,
    ) -> Payment:
        """
        Admin-only void:
        - Marks payment voided
        - Recomputes invoice amounts
        - If invoice was Paid, moves back to Confirmed and clears paid_at
        - Deactivates active payment links
        - Emits events and audit log
        """
        if admin_user.role != UserRole.ADMIN:
            raise ForbiddenError(
                "Only administrators can void payments",
                code="ADMIN_REQUIRED",
            )

        if not void_reason or not void_reason.strip():
            raise ValidationError("Void reason is required", code="VOID_REASON_REQUIRED")

        payment = payment_repo.get_by_id_locked(db, payment_id)
        if not payment:
            raise NotFoundError(f"Payment {payment_id} not found")

        if payment.status == PaymentStatus.VOIDED.value:
            raise ConflictError("Payment is already voided", code="PAYMENT_ALREADY_VOIDED")

        invoice = invoice_repo.get_by_id_locked(db, payment.invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {payment.invoice_id} not found")

        now = clock.now()
        payment.status = PaymentStatus.VOIDED.value
        payment.voided_at = now
        payment.voided_by = admin_user.id
        payment.void_reason = void_reason.strip()

        # Recompute invoice amounts
        invoice.amount_paid = max(Decimal("0.00"), invoice.amount_paid - payment.amount)
        invoice.amount_due = invoice.grand_total - invoice.amount_paid

        # If invoice was Paid, revert to Confirmed
        if invoice.status == InvoiceStatus.PAID.value:
            invoice.status = InvoiceStatus.CONFIRMED.value
            invoice.paid_at = None

        # Deactivate any active payment links (balance changed)
        invoice_repo.deactivate_active_links(
            db=db,
            invoice_id=invoice.id,
            reason="Payment voided",
            deactivated_at=now,
        )
        invoice.payment_link_url = None

        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type="payment_voided",
            actor_id=admin_user.id,
            actor_type="staff",
            from_status=InvoiceStatus.PAID.value if invoice.amount_due > 0 else invoice.status,
            to_status=invoice.status,
            details={
                "payment_id": str(payment.id),
                "voided_amount": str(payment.amount),
                "reason": void_reason.strip(),
                "new_amount_due": str(invoice.amount_due),
            },
        )

        audit_repo.log(
            db=db,
            user_id=admin_user.id,
            action="payment.voided",
            target_type="payment",
            target_id=str(payment.id),
            details={
                "invoice_id": str(invoice.id),
                "invoice_number": invoice.number,
                "amount": str(payment.amount),
                "reason": void_reason.strip(),
            },
        )

        db.flush()
        return payment


payment_service = PaymentService()
