import signal
import sys
import threading
import time
from datetime import UTC, datetime

from app.core.clock import system_clock
from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.db.session import SessionLocal
from app.repositories.outbox_repo import outbox_repo
from app.services.email.email_service import email_service
from app.services.lifecycle_service import lifecycle_service

# Event used to coordinate graceful worker termination
stop_event = threading.Event()


def handle_shutdown(signum: int, _frame) -> None:
    signame = signal.Signals(signum).name
    logger.info(f"Worker received signal {signame} ({signum}). Initiating graceful stop...")
    stop_event.set()


def process_outbox_batch() -> int:
    """
    Polls and processes a batch of pending emails from the outbox.
    Returns the number of processed emails.
    """
    with SessionLocal() as session:
        try:
            pending = outbox_repo.fetch_pending_for_processing(session, batch_size=10)
            if not pending:
                return 0

            logger.info(f"Processing {len(pending)} pending outbox email(s)...")
            count = 0
            for entry in pending:
                email_service.process_outbox_entry(session, entry)
                session.commit()
                count += 1
            return count
        except Exception as e:
            session.rollback()
            logger.error(f"Error processing outbox batch: {e}", exc_info=True)
            return 0


def run_worker() -> None:
    """
    Worker process entrypoint.
    Monitors email outbox with FOR UPDATE SKIP LOCKED, retries with exponential backoff,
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
    poll_interval = 2.0  # seconds between outbox checks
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
    last_lifecycle_date = None

    try:
        while not stop_event.is_set():
            # Check lifecycle jobs on business date rollover / startup
            today = system_clock.today()
            if today != last_lifecycle_date:
                try:
                    logger.info(
                        f"Triggering scheduled daily lifecycle jobs for {today.isoformat()}..."
                    )
                    lifecycle_service.run_lifecycle_jobs()
                    last_lifecycle_date = today
                except Exception as e:
                    logger.error(f"Error executing lifecycle jobs: {e}", exc_info=True)

            # Process outbox emails
            try:
                processed = process_outbox_batch()
                # If emails were processed, check again promptly without long delay
                if processed > 0:
                    time.sleep(0.1)
            except Exception as e:
                logger.error(f"Worker iteration error: {e}", exc_info=True)

            # Wait up to poll_interval before next iteration, responding immediately to stop signals
            stop_event.wait(timeout=poll_interval)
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
