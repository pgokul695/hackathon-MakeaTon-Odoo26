"""
Email provider interface.
"""

from abc import ABC, abstractmethod


class EmailProvider(ABC):
    @abstractmethod
    def send_email(
        self,
        to_email: str,
        subject: str,
        html_content: str,
        text_content: str,
    ) -> str:
        """
        Sends an email and returns the provider's message ID.
        Raises an exception on failure.
        """
        pass
