import signal
import sys
import threading
import time
from datetime import UTC, datetime

from app.core.config import settings
from app.core.logging import logger, setup_logging

# Event used to coordinate graceful worker termination
stop_event = threading.Event()


def handle_shutdown(signum: int, _frame) -> None:
    signame = signal.Signals(signum).name
    logger.info(f"Worker received signal {signame} ({signum}). Initiating graceful stop...")
    stop_event.set()


def run_worker() -> None:
    """
    Worker process entrypoint.
    Monitors background tasks, runs scheduled recurring jobs (e.g., billing runs in future phases),
    and emits a 60-second heartbeat.
    """
    setup_logging(settings.LOG_LEVEL)
    logger.info(
        "Brightloop Background Worker started",
        extra={"environment": settings.ENVIRONMENT, "currency": settings.DEFAULT_CURRENCY},
    )

    # Register OS signal handlers
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    heartbeat_interval = 60.0  # seconds
    last_heartbeat = time.monotonic()

    # Initial heartbeat immediately on startup
    logger.info(
        "Worker heartbeat: operational and healthy",
        extra={
            "heartbeat": True,
            "timestamp": datetime.now(UTC).isoformat(),
            "uptime_seconds": 0,
        },
    )

    start_time = time.monotonic()

    try:
        while not stop_event.is_set():
            # Wait up to 1 second per tick to respond immediately to stop signals
            stop_event.wait(timeout=1.0)
            if stop_event.is_set():
                break

            now = time.monotonic()
            if now - last_heartbeat >= heartbeat_interval:
                uptime = round(now - start_time, 1)
                logger.info(
                    "Worker heartbeat: operational and healthy",
                    extra={
                        "heartbeat": True,
                        "timestamp": datetime.now(UTC).isoformat(),
                        "uptime_seconds": uptime,
                    },
                )
                last_heartbeat = now
    finally:
        logger.info("Worker has finished in-flight work and exited cleanly.")
        sys.exit(0)


if __name__ == "__main__":
    run_worker()
