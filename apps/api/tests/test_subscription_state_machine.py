"""
Comprehensive State Machine Unit Tests.

Validates the full transition matrix across every (from_status, action) pair,
plan capability gating, quotation expiration, start date boundaries,
and product/plan constraints.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

import pytest

from app.domain.subscription.state_machine import (
    VALID_ACTION_STATUSES,
    SubscriptionAction,
    SubscriptionStatus,
    check_action_allowed,
)


@dataclass
class MockPlan:
    name: str = "Growth Plan"
    is_active: bool = True
    available_from: date | None = None
    available_to: date | None = None
    min_quantity: int = 1
    closable: bool = True
    pausable: bool = True
    renewable: bool = True
    auto_close: bool = True


@dataclass
class MockProduct:
    name: str = "CRM Pro"
    is_active: bool = True


@dataclass
class MockLine:
    quantity: int = 1
    product: Any = None


@dataclass
class MockSubscription:
    status: SubscriptionStatus = SubscriptionStatus.DRAFT
    start_date: date = date(2026, 11, 1)
    expiry_date: date = date(2027, 11, 1)
    valid_until: date | None = None
    is_paused: bool = False
    close_reason: str | None = None
    lines: list[Any] = None

    def __post_init__(self):
        if self.lines is None:
            self.lines = [MockLine(quantity=1, product=MockProduct())]


# Generate all combinations of (from_status, action)
ALL_STATUS_ACTION_PAIRS = [
    (status, action) for status in SubscriptionStatus for action in SubscriptionAction
]


@pytest.mark.parametrize("status,action", ALL_STATUS_ACTION_PAIRS)
def test_state_machine_matrix_status_eligibility(
    status: SubscriptionStatus, action: SubscriptionAction
):
    """
    Parametrized over every (status, action) cell in the transition matrix.
    If the status is not in VALID_ACTION_STATUSES[action], check_action_allowed must disallow it.
    """
    today = date(2026, 11, 1)
    is_paused = action == SubscriptionAction.RESUME
    close_reason = (
        "completed"
        if (action == SubscriptionAction.RENEW and status == SubscriptionStatus.CLOSED)
        else None
    )
    sub = MockSubscription(
        status=status,
        start_date=today,
        valid_until=date(2026, 11, 15),
        is_paused=is_paused,
        close_reason=close_reason,
    )
    plan = MockPlan()

    is_allowed, reason = check_action_allowed(
        action=action,
        status=status,
        plan=plan,
        sub=sub,
        today=today,
    )

    expected_allowed_statuses = VALID_ACTION_STATUSES[action]
    if status not in expected_allowed_statuses:
        assert is_allowed is False
        assert "is only available in states" in reason
    else:
        # If the status is eligible and sub is fully valid, it should be allowed
        assert is_allowed is True
        assert reason is None


def test_send_quotation_requires_lines():
    today = date(2026, 11, 1)
    sub = MockSubscription(status=SubscriptionStatus.DRAFT, lines=[])
    plan = MockPlan()

    allowed, reason = check_action_allowed(
        SubscriptionAction.SEND_QUOTATION,
        SubscriptionStatus.DRAFT,
        plan,
        sub,
        today,
    )
    assert allowed is False
    assert "At least one line item is required" in reason


def test_confirm_quotation_expiry():
    today = date(2026, 11, 15)
    expired_date = date(2026, 11, 10)
    sub = MockSubscription(
        status=SubscriptionStatus.QUOTATION,
        start_date=today,
        valid_until=expired_date,
    )
    plan = MockPlan()

    allowed, reason = check_action_allowed(
        SubscriptionAction.CONFIRM,
        SubscriptionStatus.QUOTATION,
        plan,
        sub,
        today,
    )
    assert allowed is False
    assert "Quotation expired on" in reason


def test_confirm_start_date_in_past():
    today = date(2026, 11, 15)
    past_start = date(2026, 11, 10)
    sub = MockSubscription(
        status=SubscriptionStatus.QUOTATION,
        start_date=past_start,
        valid_until=date(2026, 11, 20),
    )
    plan = MockPlan()

    allowed, reason = check_action_allowed(
        SubscriptionAction.CONFIRM,
        SubscriptionStatus.QUOTATION,
        plan,
        sub,
        today,
    )
    assert allowed is False
    assert "cannot be in the past" in reason


def test_confirm_plan_window_expiry():
    today = date(2026, 11, 15)
    sub = MockSubscription(
        status=SubscriptionStatus.QUOTATION,
        start_date=today,
        valid_until=date(2026, 11, 20),
    )
    # Plan expired yesterday
    plan = MockPlan(available_to=date(2026, 11, 14))

    allowed, reason = check_action_allowed(
        SubscriptionAction.CONFIRM,
        SubscriptionStatus.QUOTATION,
        plan,
        sub,
        today,
    )
    assert allowed is False
    assert "Plan availability window expired on" in reason


def test_confirm_archived_product():
    today = date(2026, 11, 15)
    archived_prod = MockProduct(name="Old CRM", is_active=False)
    sub = MockSubscription(
        status=SubscriptionStatus.QUOTATION,
        start_date=today,
        valid_until=date(2026, 11, 20),
        lines=[MockLine(quantity=1, product=archived_prod)],
    )
    plan = MockPlan()

    allowed, reason = check_action_allowed(
        SubscriptionAction.CONFIRM,
        SubscriptionStatus.QUOTATION,
        plan,
        sub,
        today,
    )
    assert allowed is False
    assert "is archived" in reason


def test_confirm_min_quantity_violation():
    today = date(2026, 11, 15)
    sub = MockSubscription(
        status=SubscriptionStatus.QUOTATION,
        start_date=today,
        valid_until=date(2026, 11, 20),
        lines=[MockLine(quantity=2, product=MockProduct())],
    )
    plan = MockPlan(min_quantity=5)

    allowed, reason = check_action_allowed(
        SubscriptionAction.CONFIRM,
        SubscriptionStatus.QUOTATION,
        plan,
        sub,
        today,
    )
    assert allowed is False
    assert "is below plan minimum quantity" in reason


def test_activate_before_start_date_blocked():
    today = date(2026, 11, 10)
    future_start = date(2026, 11, 15)
    sub = MockSubscription(
        status=SubscriptionStatus.CONFIRMED,
        start_date=future_start,
    )
    plan = MockPlan()

    allowed, reason = check_action_allowed(
        SubscriptionAction.ACTIVATE,
        SubscriptionStatus.CONFIRMED,
        plan,
        sub,
        today,
    )
    assert allowed is False
    assert "cannot be activated before start date" in reason


def test_pause_and_resume_lifecycle():
    today = date(2026, 11, 10)
    sub = MockSubscription(status=SubscriptionStatus.ACTIVE, is_paused=False)

    # 1. Unpausable plan blocks pause
    unpausable_plan = MockPlan(pausable=False)
    allowed, reason = check_action_allowed(
        SubscriptionAction.PAUSE,
        SubscriptionStatus.ACTIVE,
        unpausable_plan,
        sub,
        today,
    )
    assert allowed is False
    assert "does not allow pausing" in reason

    # 2. Pausable plan allows pause
    pausable_plan = MockPlan(pausable=True)
    allowed, _ = check_action_allowed(
        SubscriptionAction.PAUSE,
        SubscriptionStatus.ACTIVE,
        pausable_plan,
        sub,
        today,
    )
    assert allowed is True

    # 3. Resume when paused
    sub.is_paused = True
    allowed, _ = check_action_allowed(
        SubscriptionAction.RESUME,
        SubscriptionStatus.ACTIVE,
        pausable_plan,
        sub,
        today,
    )
    assert allowed is True

    # 4. Cannot pause already paused
    allowed, reason = check_action_allowed(
        SubscriptionAction.PAUSE,
        SubscriptionStatus.ACTIVE,
        pausable_plan,
        sub,
        today,
    )
    assert allowed is False
    assert "already paused" in reason


def test_close_and_cancel_rules():
    today = date(2026, 11, 10)
    sub_active = MockSubscription(status=SubscriptionStatus.ACTIVE)

    # 1. Active close requires closable plan
    non_closable_plan = MockPlan(closable=False)
    allowed, reason = check_action_allowed(
        SubscriptionAction.CLOSE,
        SubscriptionStatus.ACTIVE,
        non_closable_plan,
        sub_active,
        today,
    )
    assert allowed is False
    assert "does not permit early closure" in reason

    # 2. Closable plan allows close
    closable_plan = MockPlan(closable=True)
    allowed, _ = check_action_allowed(
        SubscriptionAction.CLOSE,
        SubscriptionStatus.ACTIVE,
        closable_plan,
        sub_active,
        today,
    )
    assert allowed is True

    # 3. Pre-service cancel does NOT require closable plan
    sub_draft = MockSubscription(status=SubscriptionStatus.DRAFT)
    allowed, _ = check_action_allowed(
        SubscriptionAction.CANCEL,
        SubscriptionStatus.DRAFT,
        non_closable_plan,
        sub_draft,
        today,
    )
    assert allowed is True


def test_renewal_rules():
    today = date(2026, 11, 10)
    sub = MockSubscription(status=SubscriptionStatus.ACTIVE)

    # 1. Non-renewable plan
    non_renew_plan = MockPlan(renewable=False)
    allowed, reason = check_action_allowed(
        SubscriptionAction.RENEW,
        SubscriptionStatus.ACTIVE,
        non_renew_plan,
        sub,
        today,
    )
    assert allowed is False
    assert "is not renewable" in reason

    # 2. Renewable plan allows renewal
    renew_plan = MockPlan(renewable=True)
    allowed, _ = check_action_allowed(
        SubscriptionAction.RENEW,
        SubscriptionStatus.ACTIVE,
        renew_plan,
        sub,
        today,
    )
    assert allowed is True

    # 3. Existing open renewal blocks second renewal
    allowed, reason = check_action_allowed(
        SubscriptionAction.RENEW,
        SubscriptionStatus.ACTIVE,
        renew_plan,
        sub,
        today,
        open_renewals_count=1,
    )
    assert allowed is False
    assert "open renewal subscription already exists" in reason

    # 4. Closed subscription can only be renewed if completed
    sub_closed_cancelled = MockSubscription(
        status=SubscriptionStatus.CLOSED, close_reason="cancelled"
    )
    allowed, reason = check_action_allowed(
        SubscriptionAction.RENEW,
        SubscriptionStatus.CLOSED,
        renew_plan,
        sub_closed_cancelled,
        today,
    )
    assert allowed is False
    assert "only be renewed if completed" in reason

    sub_closed_completed = MockSubscription(
        status=SubscriptionStatus.CLOSED, close_reason="completed"
    )
    allowed, _ = check_action_allowed(
        SubscriptionAction.RENEW,
        SubscriptionStatus.CLOSED,
        renew_plan,
        sub_closed_completed,
        today,
    )
    assert allowed is True
