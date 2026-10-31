"""
Email outbox repository for reliable asynchronous transactional email delivery.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.email import EmailOutbox, EmailStatus


class OutboxRepository:
    model = EmailOutbox

    def enqueue(
        self,
        session: Session | None = None,
        to_email: str = "",
        template: str = "",
        subject: str = "",
        payload: dict | None = None,
        scheduled_at: datetime | None = None,
        reference_type: str | None = None,
        reference_id: str | None = None,
        *,
        db: Session | None = None,
    ) -> EmailOutbox:
        s = session if session is not None else db
        if s is None:
            raise ValueError("session or db is required for outbox enqueue")
        outbox_entry = EmailOutbox(
            to_email=to_email.strip().lower(),
            template=template,
            subject=subject,
            payload=payload or {},
            status=EmailStatus.PENDING,
            scheduled_at=scheduled_at or datetime.now(UTC),
            reference_type=reference_type,
            reference_id=reference_id,
        )
        s.add(outbox_entry)
        s.flush()
        return outbox_entry

    def fetch_pending_for_processing(
        self,
        session: Session,
        batch_size: int = 10,
    ) -> list[EmailOutbox]:
        """
        Fetches up to batch_size pending emails ready to send.
        Uses FOR UPDATE SKIP LOCKED on PostgreSQL to allow concurrent workers.
        Gracefully handles SQLite in test environments.
        """
        now = datetime.now(UTC)
        stmt = (
            select(EmailOutbox)
            .where(
                EmailOutbox.status == EmailStatus.PENDING,
                EmailOutbox.scheduled_at <= now,
            )
            .order_by(EmailOutbox.scheduled_at.asc())
            .limit(batch_size)
        )

        # Apply FOR UPDATE SKIP LOCKED if supported (PostgreSQL)
        bind = session.get_bind()
        if bind and bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)

        return list(session.execute(stmt).scalars().all())

    def mark_sent(
        self,
        session: Session,
        outbox_id: uuid.UUID,
        provider_message_id: str | None = None,
    ) -> None:
        now = datetime.now(UTC)
        entry = session.get(EmailOutbox, outbox_id)
        if entry:
            entry.status = EmailStatus.SENT
            entry.sent_at = now
            entry.provider_message_id = provider_message_id
            session.add(entry)
            session.flush()

    def mark_attempt_failed(
        self,
        session: Session,
        outbox_id: uuid.UUID,
        error_message: str,
        max_attempts: int = 5,
        base_backoff_seconds: int = 30,
    ) -> None:
        """
        Records failure and computes exponential backoff:
        attempt 1: 30s
        attempt 2: 60s
        attempt 3: 120s
        attempt 4: 240s
        attempt 5: marked FAILED permanently
        """
        now = datetime.now(UTC)
        entry = session.get(EmailOutbox, outbox_id)
        if entry:
            entry.attempts += 1
            entry.last_error = error_message[:1000]

            if entry.attempts >= max_attempts:
                entry.status = EmailStatus.FAILED
            else:
                backoff_multiplier = 2 ** (entry.attempts - 1)
                entry.scheduled_at = now + timedelta(
                    seconds=base_backoff_seconds * backoff_multiplier
                )

            session.add(entry)
            session.flush()


outbox_repo = OutboxRepository()
