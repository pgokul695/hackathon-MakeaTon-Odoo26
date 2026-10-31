"""
Resend email provider implementation using the official Resend SDK.
"""

from typing import Any

import resend

from app.core.config import settings
from app.core.logging import logger
from app.services.email.provider import EmailProvider


class ResendProvider(EmailProvider):
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key or settings.RESEND_API_KEY
        resend.api_key = self.api_key

    def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: str,
    ) -> str:
        logger.info(f"Sending email via Resend to {to_email} (Subject: {subject})")
        params: dict[str, Any] = {
            "from": settings.EMAIL_FROM,
            "to": [to_email],
            "subject": subject,
            "html": html_content,
            "text": text_content,
        }
        if settings.EMAIL_REPLY_TO:
            params["reply_to"] = settings.EMAIL_REPLY_TO

        response = resend.Emails.send(params)
        msg_id = ""
        if isinstance(response, dict):
            msg_id = str(response.get("id", ""))
        elif hasattr(response, "id"):
            msg_id = str(response.id)

        logger.info(f"Resend delivery accepted: message_id={msg_id}")
        return msg_id or "resend-msg-unknown"
