"""
Rate limiter tests:
- Sliding window enforcement
- Threshold triggering and retry calculation
- Key reset functionality
"""

from app.core.rate_limit import InMemoryRateLimiter


def test_in_memory_rate_limiter_allows_under_limit():
    limiter = InMemoryRateLimiter()
    for _ in range(5):
        result = limiter.check_rate_limit("test-key", max_requests=5, window_seconds=10)
        assert result.allowed is True
    assert result.remaining == 0


def test_in_memory_rate_limiter_blocks_over_limit():
    limiter = InMemoryRateLimiter()
    for _ in range(3):
        limiter.check_rate_limit("ip:127.0.0.1", max_requests=3, window_seconds=5)

    # 4th request must be blocked
    blocked = limiter.check_rate_limit("ip:127.0.0.1", max_requests=3, window_seconds=5)
    assert blocked.allowed is False
    assert blocked.remaining == 0
    assert blocked.reset_after_seconds > 0


def test_in_memory_rate_limiter_reset():
    limiter = InMemoryRateLimiter()
    for _ in range(2):
        limiter.check_rate_limit("reset-me", max_requests=2, window_seconds=10)

    # Currently blocked
    assert limiter.check_rate_limit("reset-me", max_requests=2, window_seconds=10).allowed is False

    # Reset single key
    limiter.reset("reset-me")
    assert limiter.check_rate_limit("reset-me", max_requests=2, window_seconds=10).allowed is True
