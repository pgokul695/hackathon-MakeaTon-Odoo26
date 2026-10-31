"""
Email outbox and worker retry tests:
- Outbox persistence
- Delivery success and message ID recording
- Retry backoff on provider failure
- Permanent failure state after 5 attempts
"""

from sqlalchemy.orm import Session

from app.models.email import EmailStatus
from app.repositories import outbox_repo
from app.services.email.email_service import EmailService
from app.services.email.provider import EmailProvider


class FakeEmailProvider(EmailProvider):
    def __init__(self, should_fail: bool = False, error_msg: str = "Network error") -> None:
        self.should_fail = should_fail
        self.error_msg = error_msg
        self.sent_emails: list[dict] = []

    def send_email(self, to_email: str, subject: str, html_content: str, text_content: str) -> str:
        if self.should_fail:
            raise RuntimeError(self.error_msg)
        msg_id = f"fake-msg-{len(self.sent_emails) + 1}"
        self.sent_emails.append(
            {
                "to": to_email,
                "subject": subject,
                "html": html_content,
                "text": text_content,
                "id": msg_id,
            }
        )
        return msg_id


def test_email_outbox_send_success(db_session: Session):
    fake_provider = FakeEmailProvider(should_fail=False)
    service = EmailService(provider=fake_provider, outbox_repository=outbox_repo)

    entry = service.enqueue(
        session=db_session,
        to_email="customer@example.com",
        template="welcome",
        subject="Welcome to Brightloop",
        context={"name": "Alice", "email": "customer@example.com"},
    )
    db_session.commit()

    assert entry.status == EmailStatus.PENDING

    # Process outbox entry
    success = service.process_outbox_entry(db_session, entry)
    db_session.commit()

    assert success is True
    assert entry.status == EmailStatus.SENT
    assert entry.provider_message_id == "fake-msg-1"
    assert entry.sent_at is not None
    assert len(fake_provider.sent_emails) == 1


def test_email_outbox_retry_and_backoff(db_session: Session):
    failing_provider = FakeEmailProvider(
        should_fail=True, error_msg="Resend API 500 Internal Error"
    )
    service = EmailService(provider=failing_provider, outbox_repository=outbox_repo)

    entry = service.enqueue(
        session=db_session,
        to_email="retry@example.com",
        template="verify_email",
        subject="Verify Email",
        context={"name": "Bob", "email": "retry@example.com", "token": "testtoken123"},
    )
    db_session.commit()

    # Attempt 1 -> fails, scheduled for future retry
    service.process_outbox_entry(db_session, entry)
    db_session.commit()

    assert entry.status == EmailStatus.PENDING
    assert entry.attempts == 1
    assert "Resend API 500" in entry.last_error

    # Attempt 2, 3, 4
    for expected_attempt in range(2, 5):
        service.process_outbox_entry(db_session, entry)
        db_session.commit()
        assert entry.status == EmailStatus.PENDING
        assert entry.attempts == expected_attempt

    # Attempt 5 -> permanently marked FAILED
    service.process_outbox_entry(db_session, entry)
    db_session.commit()

    assert entry.attempts == 5
    assert entry.status == EmailStatus.FAILED
