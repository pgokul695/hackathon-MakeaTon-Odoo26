import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.models.invoice import (
    DiscountRedemption,
    Invoice,
    InvoiceStatus,
)
from app.repositories.audit_repo import audit_repo
from app.repositories.invoice_repo import invoice_repo
from app.repositories.outbox_repo import outbox_repo


class InvoicingService:
    def get_invoice(self, db: Session, invoice_id: uuid.UUID) -> Invoice:
        invoice = invoice_repo.get_by_id(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")
        return invoice

    def confirm_invoice(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
    ) -> Invoice:
        """
        Confirms a draft invoice:
        - Locks row FOR UPDATE
        - Validates status is draft
        - Assigns gap-free sequential number INV-{YYYY}-{NNNNNN}
        - Sets status=confirmed, amount_due=grand_total, amount_paid=0
        - Emits invoice_event and audit_log
        """
        invoice = invoice_repo.get_by_id_locked(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        if invoice.status != InvoiceStatus.DRAFT.value:
            raise ConflictError(
                f"Only DRAFT invoices can be confirmed. Current status: '{invoice.status}'",
                code="INVOICE_NOT_DRAFT",
            )

        if not invoice.lines:
            raise ValidationError(
                "Cannot confirm invoice with no lines",
                code="INVOICE_EMPTY",
            )

        year = invoice.issue_date.year
        number = invoice_repo.get_next_number(db, year)

        invoice.number = number
        invoice.status = InvoiceStatus.CONFIRMED.value
        invoice.amount_paid = Decimal("0.00")
        invoice.amount_due = invoice.grand_total

        # If grand total is 0.00, automatically mark as Paid
        if invoice.grand_total == Decimal("0.00"):
            invoice.status = InvoiceStatus.PAID.value
            invoice.paid_at = clock.now()

        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type="confirmed",
            actor_id=user_id,
            actor_type="staff" if user_id else "system",
            from_status=InvoiceStatus.DRAFT.value,
            to_status=invoice.status,
            details={"invoice_number": number, "grand_total": str(invoice.grand_total)},
        )

        audit_repo.log(
            db=db,
            user_id=user_id,
            action="invoice.confirmed",
            target_type="invoice",
            target_id=str(invoice.id),
            details={"invoice_number": number, "status": invoice.status},
        )

        db.flush()
        return invoice

    def cancel_invoice(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        reason: str,
        user_id: uuid.UUID | None = None,
    ) -> Invoice:
        """
        Cancels an invoice:
        - Locks row FOR UPDATE
        - Rejected if status is Paid or amount_paid > 0 (INVOICE_HAS_PAYMENTS)
        - Deactivates active payment link
        - Releases any discount redemptions
        """
        invoice = invoice_repo.get_by_id_locked(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        if invoice.status == InvoiceStatus.CANCELLED.value:
            raise ConflictError("Invoice is already cancelled", code="INVOICE_ALREADY_CANCELLED")

        if invoice.status == InvoiceStatus.PAID.value:
            raise ConflictError("Cannot cancel a paid invoice", code="INVOICE_ALREADY_PAID")

        if invoice.amount_paid > Decimal("0.00"):
            raise ConflictError(
                "Cannot cancel invoice that has recorded payments. Void payments first.",
                code="INVOICE_HAS_PAYMENTS",
            )

        prev_status = invoice.status
        now = clock.now()
        invoice.status = InvoiceStatus.CANCELLED.value
        invoice.cancelled_at = now
        invoice.cancellation_reason = reason

        # Deactivate any active payment link
        invoice_repo.deactivate_active_links(
            db=db,
            invoice_id=invoice.id,
            reason="Invoice cancelled",
            deactivated_at=now,
        )
        invoice.payment_link_url = None

        # Release any discount redemptions
        redemptions = (
            db.query(DiscountRedemption)
            .filter(
                DiscountRedemption.invoice_id == invoice.id,
                DiscountRedemption.released_at.is_(None),
            )
            .all()
        )
        for red in redemptions:
            red.released_at = now

        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type="cancelled",
            actor_id=user_id,
            actor_type="staff" if user_id else "system",
            from_status=prev_status,
            to_status=InvoiceStatus.CANCELLED.value,
            details={"reason": reason},
        )

        audit_repo.log(
            db=db,
            user_id=user_id,
            action="invoice.cancelled",
            target_type="invoice",
            target_id=str(invoice.id),
            details={"reason": reason},
        )

        db.flush()
        return invoice

    def bulk_confirm(
        self,
        db: Session,
        invoice_ids: list[uuid.UUID],
        user_id: uuid.UUID | None = None,
    ) -> tuple[int, list[dict[str, Any]]]:
        confirmed_count = 0
        errors = []
        for inv_id in invoice_ids:
            try:
                self.confirm_invoice(db, inv_id, user_id=user_id)
                confirmed_count += 1
            except Exception as e:
                errors.append({"invoice_id": str(inv_id), "error": str(e)})
        return confirmed_count, errors

    def send_invoice_email(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
    ) -> None:
        """
        Enqueues invoice email to customer via email outbox.
        """
        invoice = invoice_repo.get_by_id(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        if invoice.status == InvoiceStatus.DRAFT.value:
            raise ConflictError("Draft invoices cannot be sent", code="INVOICE_NOT_CONFIRMED")

        if not invoice.customer_email:
            raise ValidationError("Customer has no email address", code="CUSTOMER_NO_EMAIL")

        payload = {
            "invoice_number": invoice.number,
            "customer_name": invoice.customer_name or "Valued Customer",
            "issue_date": str(invoice.issue_date),
            "due_date": str(invoice.due_date),
            "grand_total": f"{invoice.grand_total:.2f}",
            "amount_due": f"{invoice.amount_due:.2f}",
            "currency": invoice.currency,
            "payment_link_url": invoice.payment_link_url,
            "has_payment_link": bool(invoice.payment_link_url),
            "status": invoice.status,
        }

        outbox_repo.enqueue(
            db=db,
            to_email=invoice.customer_email,
            template="invoice_sent",
            subject=f"Invoice {invoice.number} from Brightloop Software",
            payload=payload,
            reference_type="invoice",
            reference_id=invoice.id,
        )

        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type="sent",
            actor_id=user_id,
            actor_type="staff" if user_id else "system",
            details={"to_email": invoice.customer_email},
        )

        db.flush()


invoicing_service = InvoicingService()
