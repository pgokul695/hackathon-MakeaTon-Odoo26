"""
Email services module.
"""

from app.services.email.console_provider import ConsoleProvider
from app.services.email.email_service import EmailService, email_service
from app.services.email.provider import EmailProvider
from app.services.email.resend_provider import ResendProvider

__all__ = [
    "ConsoleProvider",
    "EmailProvider",
    "EmailService",
    "ResendProvider",
    "email_service",
]
