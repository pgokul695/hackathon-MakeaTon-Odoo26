"""
Rate limiting interface and in-memory implementation.

Architecture Note:
This module provides an in-memory sliding window rate limiter designed behind
the RateLimiter interface. In multi-instance / production environments with
shared worker nodes, this implementation can be swapped for a Redis-backed
rate limiter (e.g., using Redis sorted sets or token bucket algorithms)
without changing caller service or dependency code.
"""

import threading
import time
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass


@dataclass
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_after_seconds: int


class BaseRateLimiter(ABC):
    """Abstract base class / interface for rate limiting."""

    @abstractmethod
    def check_rate_limit(
        self,
        key: str,
        max_requests: int,
        window_seconds: int,
    ) -> RateLimitResult:
        """
        Check and record a request for the given key.
        Returns RateLimitResult indicating whether the request is allowed
        and how long until the limit resets.
        """
        pass

    @abstractmethod
    def reset(self, key: str | None = None) -> None:
        """Reset rate limit for a specific key, or all keys if key is None."""
        pass


class InMemoryRateLimiter(BaseRateLimiter):
    """
    Thread-safe in-memory sliding window rate limiter.
    Stores timestamps of requests per key and purges stale timestamps.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._history: dict[str, list[float]] = defaultdict(list)

    def check_rate_limit(
        self,
        key: str,
        max_requests: int,
        window_seconds: int,
    ) -> RateLimitResult:
        now = time.time()
        window_start = now - window_seconds

        with self._lock:
            timestamps = self._history[key]
            # Prune timestamps older than window_start
            valid_timestamps = [ts for ts in timestamps if ts > window_start]
            self._history[key] = valid_timestamps

            if len(valid_timestamps) >= max_requests:
                # Rate limit exceeded. Earliest timestamp inside window determines reset time.
                oldest_in_window = valid_timestamps[0]
                reset_after = max(1, int((oldest_in_window + window_seconds) - now))
                return RateLimitResult(
                    allowed=False,
                    limit=max_requests,
                    remaining=0,
                    reset_after_seconds=reset_after,
                )

            # Record this request
            valid_timestamps.append(now)
            remaining = max(0, max_requests - len(valid_timestamps))
            reset_after = window_seconds

            return RateLimitResult(
                allowed=True,
                limit=max_requests,
                remaining=remaining,
                reset_after_seconds=reset_after,
            )

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is not None:
                self._history.pop(key, None)
            else:
                self._history.clear()


# Default singleton instance
rate_limiter: BaseRateLimiter = InMemoryRateLimiter()
