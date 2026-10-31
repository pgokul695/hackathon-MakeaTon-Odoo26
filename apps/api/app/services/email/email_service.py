"""
Email service managing template rendering, outbox persistence, and delivery dispatch.
"""

from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings
from app.core.logging import logger
from app.models.email import EmailOutbox
from app.repositories.outbox_repo import OutboxRepository, outbox_repo
from app.services.email.console_provider import ConsoleProvider
from app.services.email.provider import EmailProvider
from app.services.email.resend_provider import ResendProvider


class EmailService:
    def __init__(
        self,
        provider: EmailProvider | None = None,
        outbox_repository: OutboxRepository | None = None,
    ) -> None:
        self.repo = outbox_repository or outbox_repo

        if provider is not None:
            self.provider = provider
        elif settings.RESEND_API_KEY:
            self.provider = ResendProvider()
        else:
            self.provider = ConsoleProvider()

        # Set up Jinja2 templates environment
        template_dir = Path(__file__).resolve().parent.parent.parent / "templates"
        self.jinja_env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def render(self, template_name: str, context: dict[str, Any]) -> tuple[str, str]:
        """
        Renders both HTML and plain-text versions of a template.
        template_name should be base name, e.g. 'verify_email', 'welcome'.
        """
        full_context = {
            "frontend_url": settings.FRONTEND_URL,
            "reply_to": settings.EMAIL_REPLY_TO,
            **context,
        }

        html_template = self.jinja_env.get_template(f"email/{template_name}.html")
        text_template = self.jinja_env.get_template(f"email/{template_name}.txt")

        html_content = html_template.render(**full_context)
        text_content = text_template.render(**full_context)

        return html_content, text_content

    def enqueue(
        self,
        session: Any,
        to_email: str,
        template: str,
        subject: str,
        context: dict[str, Any],
    ) -> EmailOutbox:
        """
        Persists email to email_outbox table. Source of truth for sending.
        """
        entry = self.repo.enqueue(
            session=session,
            to_email=to_email,
            template=template,
            subject=subject,
            payload=context,
        )
        logger.info(f"Enqueued email to {to_email} (template={template}, outbox_id={entry.id})")
        return entry

    def process_outbox_entry(self, session: Any, entry: EmailOutbox) -> bool:
        """
        Renders and dispatches a single outbox row. Updates outbox status accordingly.
        Returns True on success, False on failure.
        """
        try:
            html_content, text_content = self.render(entry.template, entry.payload or {})
            msg_id = self.provider.send_email(
                to_email=entry.to_email,
                subject=entry.subject,
                html_content=html_content,
                text_content=text_content,
            )
            self.repo.mark_sent(session, entry.id, provider_message_id=msg_id)
            return True
        except Exception as e:
            logger.error(
                f"Failed delivering email outbox {entry.id} to {entry.to_email}: {e}",
                exc_info=True,
            )
            self.repo.mark_attempt_failed(session, entry.id, error_message=str(e))
            return False


email_service = EmailService()
