"""
Injectable Clock Service for Deterministic Business Time.

Provides consistent UTC timestamps for database storage and business-local dates
(based on BUSINESS_TIMEZONE, default Asia/Kolkata) for all date comparisons,
worker schedules, and quotation validity evaluations.

Allows tests to freeze time or travel in time deterministically.
"""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.core.config import settings


class Clock:
    def __init__(self, tz_name: str | None = None) -> None:
        self._tz_name = tz_name or settings.BUSINESS_TIMEZONE
        self._fixed_now: datetime | None = None

    @property
    def timezone_name(self) -> str:
        return self._tz_name

    @property
    def timezone(self) -> ZoneInfo:
        return ZoneInfo(self._tz_name)

    def now(self) -> datetime:
        """Returns the current timezone-aware datetime in UTC."""
        if self._fixed_now is not None:
            return self._fixed_now.astimezone(UTC)
        return datetime.now(UTC)

    def business_now(self) -> datetime:
        """Returns the current timezone-aware datetime converted to the business timezone."""
        return self.now().astimezone(self.timezone)

    def today(self) -> date:
        """Returns today's date evaluated in the business timezone."""
        return self.business_now().date()

    def set_time(self, dt: datetime) -> None:
        """
        Freeze or travel time for testing.
        If naive datetime is passed, it is assumed to be in the business timezone.
        """
        if dt.tzinfo is None:
            self._fixed_now = dt.replace(tzinfo=self.timezone)
        else:
            self._fixed_now = dt

    def reset(self) -> None:
        """Restore live system time."""
        self._fixed_now = None


# Global system clock singleton
system_clock = Clock()
clock = system_clock


def get_clock() -> Clock:
    """FastAPI dependency for accessing the application Clock."""
    return system_clock
