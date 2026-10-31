"""
Deterministic Subscription State Machine & Transition Rules.

Encapsulates transition guards, plan-capability gating, and contextual allowed actions.
Used by the subscription service to guarantee that only valid, authorized transitions occur.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from app.core.clock import Clock


class SubscriptionStatus(StrEnum):
    DRAFT = "draft"
    QUOTATION = "quotation"
    CONFIRMED = "confirmed"
    ACTIVE = "active"
    CLOSED = "closed"


class SubscriptionCloseReason(StrEnum):
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    CUSTOMER_REQUEST = "customer_request"
    NON_PAYMENT = "non_payment"
    OTHER = "other"


class SubscriptionEventType(StrEnum):
    CREATED = "created"
    STATUS_CHANGED = "status_changed"
    PAUSED = "paused"
    RESUMED = "resumed"
    LINES_CHANGED = "lines_changed"
    VALIDITY_EXTENDED = "validity_extended"
    RENEWED = "renewed"
    NOTE = "note"


class SubscriptionAction(StrEnum):
    SEND_QUOTATION = "send_quotation"
    EXTEND_VALIDITY = "extend_validity"
    CONFIRM = "confirm"
    ACTIVATE = "activate"
    PAUSE = "pause"
    RESUME = "resume"
    CLOSE = "close"
    CANCEL = "cancel"
    RENEW = "renew"
    CHANGE_LINES = "change_lines"
    DELETE = "delete"


@dataclass(frozen=True)
class ActionCapability:
    action: str
    allowed: bool
    disabled_reason: str | None = None


# Matrix defining valid (from_status -> action) transition candidates
VALID_ACTION_STATUSES: dict[SubscriptionAction, set[SubscriptionStatus]] = {
    SubscriptionAction.SEND_QUOTATION: {SubscriptionStatus.DRAFT},
    SubscriptionAction.EXTEND_VALIDITY: {SubscriptionStatus.QUOTATION},
    SubscriptionAction.CONFIRM: {SubscriptionStatus.QUOTATION},
    SubscriptionAction.ACTIVATE: {SubscriptionStatus.CONFIRMED},
    SubscriptionAction.PAUSE: {SubscriptionStatus.ACTIVE},
    SubscriptionAction.RESUME: {SubscriptionStatus.ACTIVE},
    SubscriptionAction.CLOSE: {SubscriptionStatus.ACTIVE},
    SubscriptionAction.CANCEL: {
        SubscriptionStatus.DRAFT,
        SubscriptionStatus.QUOTATION,
        SubscriptionStatus.CONFIRMED,
    },
    SubscriptionAction.RENEW: {SubscriptionStatus.ACTIVE, SubscriptionStatus.CLOSED},
    SubscriptionAction.CHANGE_LINES: {
        SubscriptionStatus.CONFIRMED,
        SubscriptionStatus.ACTIVE,
    },
    SubscriptionAction.DELETE: {SubscriptionStatus.DRAFT},
}


def check_action_allowed(
    action: SubscriptionAction,
    status: SubscriptionStatus,
    plan: Any,
    sub: Any,
    today: date,
    open_renewals_count: int = 0,
) -> tuple[bool, str | None]:
    """
    Evaluates whether an action is permitted given current state, plan capabilities,
    and business time. Returns (is_allowed, disabled_reason).
    """
    # 1. Status eligibility
    allowed_statuses = VALID_ACTION_STATUSES.get(action, set())
    if status not in allowed_statuses:
        allowed_list = ", ".join(s.value for s in allowed_statuses)
        return (
            False,
            f"Action '{action.value}' is only available in states: "
            f"{allowed_list} (current: {status.value})",
        )

    # 2. Action-specific guards
    if action == SubscriptionAction.SEND_QUOTATION:
        lines = getattr(sub, "lines", [])
        if len(lines) == 0:
            return False, "At least one line item is required to send a quotation"
        return True, None

    if action == SubscriptionAction.EXTEND_VALIDITY:
        return True, None

    if action == SubscriptionAction.CONFIRM:
        valid_until = getattr(sub, "valid_until", None)
        if valid_until and today > valid_until:
            return (
                False,
                f"Quotation expired on {valid_until.isoformat()}. "
                "Extend validity before confirming.",
            )

        start_date = getattr(sub, "start_date", None)
        if start_date and start_date < today:
            return False, f"Start date ({start_date.isoformat()}) cannot be in the past"

        # Check plan availability
        if plan:
            if not getattr(plan, "is_active", True):
                return False, f"Plan '{getattr(plan, 'name', 'Selected plan')}' is archived"
            avail_from = getattr(plan, "available_from", None)
            avail_to = getattr(plan, "available_to", None)
            if avail_from and today < avail_from:
                return False, f"Plan is not yet available (available from {avail_from.isoformat()})"
            if avail_to and today > avail_to:
                return False, f"Plan availability window expired on {avail_to.isoformat()}"

        # Check line products and min_quantity
        min_qty = getattr(plan, "min_quantity", 1) if plan else 1
        lines = getattr(sub, "lines", [])
        if len(lines) == 0:
            return False, "At least one line item is required"

        for line in lines:
            qty = getattr(line, "quantity", 1)
            if qty < min_qty:
                return False, f"Line quantity ({qty}) is below plan minimum quantity ({min_qty})"
            prod = getattr(line, "product", None)
            if prod and not getattr(prod, "is_active", True):
                return False, f"Product '{getattr(prod, 'name', 'item')}' is archived"

        return True, None

    if action == SubscriptionAction.ACTIVATE:
        start_date = getattr(sub, "start_date", None)
        if start_date and start_date > today:
            return (
                False,
                f"Subscription cannot be activated before start date ({start_date.isoformat()})",
            )
        return True, None

    if action == SubscriptionAction.PAUSE:
        if getattr(sub, "is_paused", False):
            return False, "Subscription is already paused"
        if plan and not getattr(plan, "pausable", False):
            return False, f"Plan '{getattr(plan, 'name', 'Plan')}' does not allow pausing"
        return True, None

    if action == SubscriptionAction.RESUME:
        if not getattr(sub, "is_paused", False):
            return False, "Subscription is not currently paused"
        return True, None

    if action == SubscriptionAction.CLOSE:
        if plan and not getattr(plan, "closable", False):
            return False, f"Plan '{getattr(plan, 'name', 'Plan')}' does not permit early closure"
        return True, None

    if action == SubscriptionAction.CANCEL:
        return True, None

    if action == SubscriptionAction.RENEW:
        if plan and not getattr(plan, "renewable", False):
            return False, f"Plan '{getattr(plan, 'name', 'Plan')}' is not renewable"
        if status == SubscriptionStatus.CLOSED:
            close_reason = getattr(sub, "close_reason", None)
            if close_reason != "completed":
                return (
                    False,
                    f"Closed subscriptions can only be renewed if completed "
                    f"(current reason: {close_reason or 'unknown'})",
                )
        if open_renewals_count > 0:
            return False, "An open renewal subscription already exists for this subscription"
        return True, None

    if action == SubscriptionAction.CHANGE_LINES:
        return True, None

    if action == SubscriptionAction.DELETE:
        return True, None

    return False, "Unknown action"


def get_all_allowed_actions(
    status: SubscriptionStatus,
    plan: Any,
    sub: Any,
    clock: Clock,
    open_renewals_count: int = 0,
) -> list[ActionCapability]:
    """
    Computes capabilities and disabled reasons across all subscription actions
    to drive the staff UI buttons and tooltips.
    """
    today = clock.today()
    capabilities: list[ActionCapability] = []

    for action in SubscriptionAction:
        allowed, reason = check_action_allowed(
            action=action,
            status=status,
            plan=plan,
            sub=sub,
            today=today,
            open_renewals_count=open_renewals_count,
        )
        capabilities.append(
            ActionCapability(
                action=action.value,
                allowed=allowed,
                disabled_reason=reason,
            )
        )

    return capabilities
