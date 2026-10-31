import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import clock
from app.core.errors import ConflictError, NotFoundError, RateLimitExceededError, ValidationError
from app.models.dashboard import ReminderLog
from app.models.invoice import Invoice, InvoiceStatus
from app.repositories.audit_repo import audit_repo
from app.repositories.invoice_repo import invoice_repo
from app.repositories.outbox_repo import outbox_repo


class ReminderService:
    DEFAULT_OVERDUE_OFFSETS = [1, 7, 14]
    MAX_REMINDERS_PER_INVOICE = 3

    def send_overdue_reminders(
        self,
        db: Session,
        offsets: list[int] | None = None,
    ) -> int:
        """
        Automated worker job: checks confirmed overdue invoices and sends
        idempotent reminders at specified day offsets (default 1, 7, 14 days).
        """
        today = clock.today()
        offsets = offsets or self.DEFAULT_OVERDUE_OFFSETS
        sent_count = 0

        for offset in offsets:
            target_due = today - timedelta(days=offset)
            # Find candidate invoices
            stmt = select(Invoice).where(
                Invoice.status == InvoiceStatus.CONFIRMED.value,
                Invoice.due_date == target_due,
                Invoice.amount_due > 0,
            )
            invoices = db.execute(stmt).scalars().all()

            for inv in invoices:
                # Check if already logged for this offset
                check_stmt = select(ReminderLog).where(
                    ReminderLog.invoice_id == inv.id,
                    ReminderLog.kind == "overdue",
                    ReminderLog.offset_days == offset,
                )
                existing = db.execute(check_stmt).scalar_one_or_none()
                if existing:
                    continue

                if not inv.customer_email:
                    continue

                # Enqueue email
                payload = {
                    "invoice_number": inv.number,
                    "customer_name": inv.customer_name or "Valued Customer",
                    "due_date": str(inv.due_date),
                    "amount_due": f"{inv.amount_due:.2f}",
                    "currency": inv.currency,
                    "is_overdue": True,
                    "has_payment_link": bool(inv.payment_link_url),
                    "payment_link_url": inv.payment_link_url,
                }
                subj = (
                    f"OVERDUE: Invoice {inv.number} payment reminder "
                    f"({inv.currency} {inv.amount_due:.2f})"
                )
                outbox_entry = outbox_repo.enqueue(
                    db=db,
                    to_email=inv.customer_email,
                    template="invoice_reminder",
                    subject=subj,
                    payload=payload,
                    reference_type="invoice",
                    reference_id=inv.id,
                )

                # Log reminder
                log_row = ReminderLog(
                    invoice_id=inv.id,
                    kind="overdue",
                    offset_days=offset,
                    sent_at=clock.now(),
                    outbox_id=outbox_entry.id,
                )
                db.add(log_row)

                invoice_repo.add_event(
                    db=db,
                    invoice_id=inv.id,
                    event_type="reminder_sent",
                    actor_type="system",
                    details={"offset_days": offset, "kind": "overdue"},
                )
                sent_count += 1

        db.flush()
        return sent_count

    def send_manual_reminder(
        self,
        db: Session,
        invoice_id: uuid.UUID,
        user_id: uuid.UUID | None = None,
    ) -> None:
        """
        Manual staff trigger from dashboard or invoice page.
        Rate-limited to 1 manual reminder per day per invoice.
        """
        invoice = invoice_repo.get_by_id(db, invoice_id)
        if not invoice:
            raise NotFoundError(f"Invoice {invoice_id} not found")

        if invoice.status != InvoiceStatus.CONFIRMED.value:
            raise ConflictError(
                "Reminders can only be sent for CONFIRMED invoices",
                code="INVOICE_NOT_CONFIRMED",
            )

        if invoice.amount_due <= 0:
            raise ConflictError("Invoice has no balance due", code="INVOICE_ZERO_DUE")

        if not invoice.customer_email:
            raise ValidationError("Customer has no email address", code="CUSTOMER_NO_EMAIL")

        # Rate limit: check if a manual reminder was sent today
        today = clock.today()
        check_stmt = select(ReminderLog).where(
            ReminderLog.invoice_id == invoice.id,
            ReminderLog.kind == "manual",
            func.date(ReminderLog.sent_at) == today,
        )
        if db.execute(check_stmt).scalar_one_or_none():
            raise RateLimitExceededError(
                "A manual reminder has already been sent for this invoice today",
            )

        is_overdue = invoice.due_date < today
        payload = {
            "invoice_number": invoice.number,
            "customer_name": invoice.customer_name or "Valued Customer",
            "due_date": str(invoice.due_date),
            "amount_due": f"{invoice.amount_due:.2f}",
            "currency": invoice.currency,
            "is_overdue": is_overdue,
            "has_payment_link": bool(invoice.payment_link_url),
            "payment_link_url": invoice.payment_link_url,
        }
        subj_prefix = "OVERDUE: " if is_overdue else "Payment Reminder: "
        subj = (
            f"{subj_prefix}Invoice {invoice.number} ({invoice.currency} {invoice.amount_due:.2f})"
        )
        outbox_entry = outbox_repo.enqueue(
            db=db,
            to_email=invoice.customer_email,
            template="invoice_reminder",
            subject=subj,
            payload=payload,
            reference_type="invoice",
            reference_id=invoice.id,
        )

        log_row = ReminderLog(
            invoice_id=invoice.id,
            kind="manual",
            offset_days=0,
            sent_at=clock.now(),
            outbox_id=outbox_entry.id,
        )
        db.add(log_row)

        invoice_repo.add_event(
            db=db,
            invoice_id=invoice.id,
            event_type="reminder_sent",
            actor_id=user_id,
            actor_type="staff",
            details={"kind": "manual", "is_overdue": is_overdue},
        )

        audit_repo.log(
            db=db,
            user_id=user_id,
            action="reminder.sent_manual",
            target_type="invoice",
            target_id=str(invoice.id),
            details={"invoice_number": invoice.number},
        )

        db.flush()


reminder_service = ReminderService()
