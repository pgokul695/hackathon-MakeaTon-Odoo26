"""
Console email provider for local development and testing.
Logs full email content and links without requiring an external API key.
"""

import uuid

from app.core.logging import logger
from app.services.email.provider import EmailProvider


class ConsoleProvider(EmailProvider):
    def send_email(
        self,
        to_email: str,
        subject: str,
        _html_content: str,
        text_content: str,
    ) -> str:
        mock_id = f"console-{uuid.uuid4()}"
        separator = "=" * 70
        logger.info(
            f"\n{separator}\n"
            f"[DEV EMAIL LOG - CONSOLE PROVIDER]\n"
            f"Message ID: {mock_id}\n"
            f"To:         {to_email}\n"
            f"Subject:    {subject}\n"
            f"{'-' * 70}\n"
            f"PLAIN TEXT CONTENT:\n{text_content.strip()}\n"
            f"{separator}\n"
        )
        return mock_id
