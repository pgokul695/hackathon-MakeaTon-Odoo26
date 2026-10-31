"""
Lifecycle worker jobs service for Brightloop subscriptions.

Handles automated lifecycle transitions:
- activate_due_subscriptions: confirmed -> active (when start_date <= today)
- close_expired_subscriptions: active -> closed(completed) (when plan.auto_close
  and today > expiry_date)

Guarded by a PostgreSQL advisory lock so concurrent workers never double-run.
Each row is processed in its own transaction (failure in one row does not abort the batch).
"""

import logging
import uuid
from typing import Any

from sqlalchemy import select, text

from app.core.clock import Clock, system_clock
from app.core.config import settings
from app.db.session import SessionLocal, engine
from app.models.plan import Plan
from app.models.subscription import (
    Subscription,
    SubscriptionCloseReason,
    SubscriptionEventType,
    SubscriptionStatus,
)
from app.repositories.audit_repo import audit_repo
from app.repositories.subscription_repo import subscription_repo
from app.services.email.email_service import email_service

default_engine = engine

logger = logging.getLogger(__name__)

LIFECYCLE_ADVISORY_LOCK_ID = 74291823


class LifecycleService:
    def __init__(
        self,
        clock: Clock | None = None,
        session_factory: Any | None = None,
        engine: Any | None = None,
    ) -> None:
        self.clock = clock or system_clock
        self.session_factory = session_factory or SessionLocal
        self.engine = engine or default_engine

    def run_lifecycle_jobs(self) -> dict[str, Any]:
        """
        Executes all due lifecycle jobs with advisory lock protection.
        Returns execution statistics.
        """
        is_pg = self.engine.dialect.name == "postgresql"
        lock_conn = None

        if is_pg:
            try:
                lock_conn = self.engine.connect()
                got_lock = lock_conn.execute(
                    text("SELECT pg_try_advisory_lock(:lock_id)"),
                    {"lock_id": LIFECYCLE_ADVISORY_LOCK_ID},
                ).scalar()

                if not got_lock:
                    logger.warning("Lifecycle jobs already running on another instance, skipping.")
                    lock_conn.close()
                    return {
                        "activated": 0,
                        "closed": 0,
                        "skipped_due_to_lock": True,
                    }
            except Exception as e:
                logger.error(f"Failed to acquire PostgreSQL advisory lock: {e}", exc_info=True)
                if lock_conn:
                    lock_conn.close()
                raise

        try:
            today = self.clock.today()
            logger.info(
                f"Running subscription lifecycle jobs for business date: {today.isoformat()}"
            )

            activated = self.activate_due_subscriptions()
            closed = self.close_expired_subscriptions()

            logger.info(
                f"Lifecycle jobs completed. Activated: {activated}, Closed: {closed}",
                extra={"activated": activated, "closed": closed, "today": today.isoformat()},
            )
            return {
                "activated": activated,
                "closed": closed,
                "skipped_due_to_lock": False,
            }
        finally:
            if is_pg and lock_conn:
                try:
                    lock_conn.execute(
                        text("SELECT pg_advisory_unlock(:lock_id)"),
                        {"lock_id": LIFECYCLE_ADVISORY_LOCK_ID},
                    )
                except Exception as e:
                    logger.error(f"Error unlocking advisory lock: {e}", exc_info=True)
                finally:
                    lock_conn.close()

    def activate_due_subscriptions(self) -> int:
        """
        Finds confirmed subscriptions whose start_date <= today and activates them.
        Each subscription is processed in its own transaction.
        """
        today = self.clock.today()

        with self.session_factory() as query_session:
            stmt = (
                select(Subscription.id)
                .where(
                    Subscription.status == SubscriptionStatus.CONFIRMED.value,
                    Subscription.start_date <= today,
                )
                .order_by(Subscription.start_date.asc(), Subscription.id.asc())
            )
            sub_ids: list[uuid.UUID] = list(query_session.scalars(stmt).all())

        if not sub_ids:
            return 0

        logger.info(f"Found {len(sub_ids)} confirmed subscription(s) due for activation.")
        activated_count = 0

        for sub_id in sub_ids:
            with self.session_factory() as row_session:
                try:
                    sub = subscription_repo.get_by_id(row_session, sub_id, for_update=True)
                    if (
                        not sub
                        or sub.status != SubscriptionStatus.CONFIRMED.value
                        or sub.start_date > today
                    ):
                        continue

                    from_status = sub.status
                    sub.status = SubscriptionStatus.ACTIVE.value
                    sub.activated_at = self.clock.now()
                    sub.next_billing_date = sub.start_date
                    row_session.add(sub)

                    # Event with actor_user_id = None
                    subscription_repo.create_event(
                        session=row_session,
                        subscription_id=sub.id,
                        type=SubscriptionEventType.STATUS_CHANGED,
                        from_status=from_status,
                        to_status=sub.status,
                        actor_user_id=None,
                        reason="Scheduled lifecycle activation",
                    )

                    # Audit log with actor_user_id = None
                    audit_repo.record(
                        session=row_session,
                        actor_user_id=None,
                        action="subscription.activated",
                        entity_type="subscription",
                        entity_id=str(sub.id),
                        metadata={"automated": True},
                    )

                    row_session.commit()
                    activated_count += 1
                    logger.info(f"Activated subscription {sub.number} ({sub.id})")
                except Exception as e:
                    row_session.rollback()
                    logger.error(f"Failed to activate subscription {sub_id}: {e}", exc_info=True)

        return activated_count

    def close_expired_subscriptions(self) -> int:
        """
        Finds active subscriptions whose plan.auto_close is True and today > expiry_date,
        and marks them as closed (completed).
        Each subscription is processed in its own transaction.
        """
        today = self.clock.today()

        with self.session_factory() as query_session:
            stmt = (
                select(Subscription.id)
                .join(Plan, Subscription.plan_id == Plan.id)
                .where(
                    Subscription.status == SubscriptionStatus.ACTIVE.value,
                    Plan.auto_close.is_(True),
                    Subscription.expiry_date < today,
                )
                .order_by(Subscription.expiry_date.asc(), Subscription.id.asc())
            )
            sub_ids: list[uuid.UUID] = list(query_session.scalars(stmt).all())

        if not sub_ids:
            return 0

        logger.info(f"Found {len(sub_ids)} expired active subscription(s) due for auto-close.")
        closed_count = 0

        for sub_id in sub_ids:
            with self.session_factory() as row_session:
                try:
                    sub = subscription_repo.get_by_id(row_session, sub_id, for_update=True)
                    if (
                        not sub
                        or sub.status != SubscriptionStatus.ACTIVE.value
                        or not sub.plan.auto_close
                        or sub.expiry_date >= today
                    ):
                        continue

                    from_status = sub.status
                    sub.status = SubscriptionStatus.CLOSED.value
                    sub.closed_at = self.clock.now()
                    sub.close_reason = SubscriptionCloseReason.COMPLETED.value
                    sub.close_note = "Scheduled lifecycle auto-close after expiry"
                    row_session.add(sub)

                    # Event with actor_user_id = None
                    subscription_repo.create_event(
                        session=row_session,
                        subscription_id=sub.id,
                        type=SubscriptionEventType.STATUS_CHANGED,
                        from_status=from_status,
                        to_status=sub.status,
                        actor_user_id=None,
                        reason="Scheduled lifecycle auto-close after expiry",
                        metadata={"close_reason": SubscriptionCloseReason.COMPLETED.value},
                    )

                    # Audit log with actor_user_id = None
                    audit_repo.record(
                        session=row_session,
                        actor_user_id=None,
                        action="subscription.closed",
                        entity_type="subscription",
                        entity_id=str(sub.id),
                        metadata={"automated": True, "reason": "completed"},
                    )

                    if (
                        settings.NOTIFY_CUSTOMER_ON_LIFECYCLE
                        and sub.customer
                        and sub.customer.email
                    ):
                        email_service.enqueue(
                            session=row_session,
                            to_email=sub.customer.email,
                            template="subscription_closed",
                            subject=f"Subscription {sub.number} Closed",
                            context={
                                "customer_name": sub.customer.name,
                                "number": sub.number,
                                "plan_name": sub.plan.name,
                                "close_reason": "completed",
                                "closed_at": sub.closed_at.strftime("%B %d, %Y"),
                            },
                        )

                    row_session.commit()
                    closed_count += 1
                    logger.info(f"Auto-closed subscription {sub.number} ({sub.id})")
                except Exception as e:
                    row_session.rollback()
                    logger.error(f"Failed to auto-close subscription {sub_id}: {e}", exc_info=True)

        return closed_count


lifecycle_service = LifecycleService()
