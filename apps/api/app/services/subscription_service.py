import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.orm import Session

from app.core.clock import Clock, system_clock
from app.core.config import settings
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.pagination import KeysetParams, KeysetResponse
from app.domain.pricing.engine import compute_unit_price
from app.domain.subscription.state_machine import (
    ActionCapability,
    SubscriptionAction,
    SubscriptionEventType,
    SubscriptionStatus,
    check_action_allowed,
    get_all_allowed_actions,
)
from app.models.plan import Plan
from app.models.subscription import Subscription
from app.repositories.audit_repo import audit_repo
from app.repositories.customer_repo import customer_repo
from app.repositories.payment_term_repo import payment_term_repo
from app.repositories.plan_repo import plan_repo
from app.repositories.product_repo import product_repo
from app.repositories.quotation_template_repo import quotation_template_repo
from app.repositories.subscription_repo import subscription_repo
from app.schemas.pricing import PricingPreviewLine, PricingPreviewRequest
from app.services.email.email_service import email_service
from app.services.pricing_service import pricing_service


class SubscriptionService:
    def __init__(self, clock: Clock | None = None) -> None:
        self.clock = clock or system_clock

    def list_subscriptions(
        self,
        session: Session,
        params: KeysetParams,
        customer_id: uuid.UUID | None = None,
        plan_id: uuid.UUID | None = None,
        status: str | None = None,
        is_paused: bool | None = None,
        expiring_within_days: int | None = None,
        past_expiry: bool | None = None,
        quotation_expired: bool | None = None,
        created_from: date | None = None,
        created_to: date | None = None,
        start_from: date | None = None,
        start_to: date | None = None,
        expiry_from: date | None = None,
        expiry_to: date | None = None,
        q: str | None = None,
    ) -> KeysetResponse[Subscription]:
        return subscription_repo.list_subscriptions(
            session=session,
            params=params,
            customer_id=customer_id,
            plan_id=plan_id,
            status=status,
            is_paused=is_paused,
            expiring_within_days=expiring_within_days,
            past_expiry=past_expiry,
            quotation_expired=quotation_expired,
            created_from=created_from,
            created_to=created_to,
            start_from=start_from,
            start_to=start_to,
            expiry_from=expiry_from,
            expiry_to=expiry_to,
            q=q,
            clock=self.clock,
        )

    def get_status_counts(
        self, session: Session, customer_id: uuid.UUID | None = None
    ) -> dict[str, int]:
        return subscription_repo.get_status_counts(session=session, customer_id=customer_id)

    def get_subscription(
        self, session: Session, subscription_id: uuid.UUID, for_update: bool = False
    ) -> Subscription:
        sub = subscription_repo.get_by_id(session, subscription_id, for_update=for_update)
        if not sub:
            raise NotFoundError(f"Subscription with ID {subscription_id} not found")
        return sub

    def _calculate_estimate(
        self,
        session: Session,
        plan_id: uuid.UUID,
        lines: list[Any],
        on_date: date,
    ) -> tuple[Decimal, Decimal, Decimal, Decimal]:
        """Runs the pure pricing engine to produce single billing period snapshot totals."""
        preview_lines = []
        for ln in lines:
            if hasattr(ln, "selected_variants"):
                variant_ids = [v.id for v in ln.selected_variants]
            elif isinstance(ln, dict):
                variant_ids = ln.get("variant_ids", [])
            else:
                variant_ids = getattr(ln, "variant_ids", [])

            prod_id = getattr(ln, "product_id", None) or (
                ln.get("product_id") if isinstance(ln, dict) else None
            )
            qty = getattr(ln, "quantity", 1) or (ln.get("quantity") if isinstance(ln, dict) else 1)
            override = getattr(ln, "unit_price", None) or (
                ln.get("unit_price_override") if isinstance(ln, dict) else None
            )

            preview_lines.append(
                PricingPreviewLine(
                    product_id=prod_id,
                    variant_ids=variant_ids,
                    quantity=max(1, qty),
                    unit_price_override=override,
                )
            )

        if not preview_lines:
            plan = session.get(Plan, plan_id)
            plan_fee = plan.price if plan else Decimal("0.00")
            return plan_fee, Decimal("0.00"), Decimal("0.00"), plan_fee

        req = PricingPreviewRequest(plan_id=plan_id, lines=preview_lines, on_date=on_date)
        res = pricing_service.preview_pricing(session, req)
        return res.subtotal, res.discount_total, res.tax_total, res.grand_total

    def create_subscription(
        self,
        session: Session,
        customer_id: uuid.UUID,
        start_date: date,
        expiry_date: date,
        payment_term_id: uuid.UUID,
        plan_id: uuid.UUID | None = None,
        template_id: uuid.UUID | None = None,
        notes: str | None = None,
        lines: list[dict[str, Any]] | None = None,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        today = self.clock.today()

        # Customer check
        customer = customer_repo.get_by_id(session, customer_id)
        if not customer:
            raise NotFoundError(f"Customer with ID {customer_id} not found")
        if not customer.is_active:
            raise ValidationError("Cannot create subscription for an archived customer")

        # Payment term check
        term = payment_term_repo.get_by_id(session, payment_term_id)
        if not term:
            raise NotFoundError(f"Payment term with ID {payment_term_id} not found")
        if not term.is_active:
            raise ValidationError("Selected payment term is archived")

        # Dates validation
        if expiry_date <= start_date:
            raise ValidationError("Expiry date must be strictly after start date")

        # Template provenance flow
        chosen_plan_id = plan_id
        valid_until = None
        template_lines_data: list[dict[str, Any]] = []

        if template_id:
            template = quotation_template_repo.get_by_id(session, template_id)
            if not template:
                raise NotFoundError(f"Quotation template with ID {template_id} not found")
            if not template.is_active:
                raise ValidationError("Quotation template is archived")
            chosen_plan_id = template.plan_id
            valid_until = today + timedelta(days=template.validity_days)

            # Copy template lines
            for t_line in template.lines:
                # Re-resolve unit price at current time
                variant_objs = list(t_line.selected_variants)
                variant_ids = [v.id for v in variant_objs]
                unit_price = compute_unit_price(
                    product=t_line.product,
                    selected_variants=variant_objs,
                    override=t_line.unit_price_override,
                )
                template_lines_data.append(
                    {
                        "product_id": t_line.product_id,
                        "variant_ids": variant_ids,
                        "quantity": t_line.quantity,
                        "unit_price": unit_price,
                        "sort_order": t_line.sort_order,
                    }
                )

        if not chosen_plan_id:
            raise ValidationError(
                "plan_id is required when creating subscription without a template"
            )

        # Plan availability check (plan window governs NEW subscriptions)
        plan = plan_repo.get_by_id(session, chosen_plan_id)
        if not plan:
            raise NotFoundError(f"Plan with ID {chosen_plan_id} not found")
        if not plan.is_active:
            raise ValidationError(f"Plan '{plan.name}' is archived")
        if plan.available_from and today < plan.available_from:
            raise ValidationError(
                f"Plan is not yet available (starts {plan.available_from.isoformat()})"
            )
        if plan.available_to and today > plan.available_to:
            raise ValidationError(f"Plan window expired on {plan.available_to.isoformat()}")

        # Lines resolution
        effective_lines = template_lines_data if template_id else (lines or [])
        for ln in effective_lines:
            qty = ln.get("quantity", 1)
            if qty < plan.min_quantity:
                raise ValidationError(
                    f"Line quantity ({qty}) must be at least the plan's minimum "
                    f"quantity ({plan.min_quantity})"
                )

        # Generate atomic sequence number
        sub_number = subscription_repo.generate_number(session)

        # Calculate initial snapshot totals
        subtotal, disc_total, tax_tot, grand_tot = self._calculate_estimate(
            session=session,
            plan_id=chosen_plan_id,
            lines=effective_lines,
            on_date=today,
        )

        # Create Subscription
        sub = subscription_repo.create(
            session=session,
            number=sub_number,
            customer_id=customer_id,
            plan_id=chosen_plan_id,
            start_date=start_date,
            expiry_date=expiry_date,
            payment_term_id=payment_term_id,
            template_id=template_id,
            notes=notes,
            subtotal=subtotal,
            discount_total=disc_total,
            tax_total=tax_tot,
            grand_total=grand_tot,
        )

        if valid_until:
            sub.valid_until = valid_until

        # Create line items
        for idx, ln in enumerate(effective_lines):
            prod_id = ln["product_id"]
            prod = product_repo.get_by_id(session, prod_id)
            if not prod or not prod.is_active:
                raise ValidationError(f"Product {prod_id} is inactive or does not exist")

            var_ids = ln.get("variant_ids", [])
            var_objs = []
            if var_ids:
                var_objs = [product_repo.get_variant_by_id(session, vid) for vid in var_ids]
                for v in var_objs:
                    if not v or not v.is_active or v.product_id != prod_id:
                        raise ValidationError(
                            f"Invalid or inactive variant {v.id if v else 'unknown'}"
                        )

            unit_price = ln.get("unit_price")
            if unit_price is None:
                unit_price = compute_unit_price(
                    product=prod,
                    selected_variants=var_objs,
                    override=ln.get("unit_price_override"),
                )

            subscription_repo.create_line(
                session=session,
                subscription_id=sub.id,
                product_id=prod_id,
                quantity=max(1, ln.get("quantity", 1)),
                unit_price=unit_price,
                sort_order=ln.get("sort_order", idx),
                variant_ids=var_ids,
            )

        # Write created event & audit log
        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.CREATED,
            from_status=None,
            to_status=SubscriptionStatus.DRAFT.value,
            actor_user_id=actor_user_id,
            reason="Subscription created",
            metadata={
                "number": sub.number,
                "customer_name": customer.name,
                "plan_name": plan.name,
                "template_id": str(template_id) if template_id else None,
            },
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.created",
            entity_type="subscription",
            entity_id=str(sub.id),
            metadata={"number": sub.number, "grand_total": str(sub.grand_total)},
        )

        return self.get_subscription(session, sub.id)

    # --------------------------------------------------------------------------
    # Lifecycle Action Handlers (All Locking Row with FOR UPDATE)
    # --------------------------------------------------------------------------

    def send_quotation(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        send_email: bool = False,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        allowed, reason = check_action_allowed(
            action=SubscriptionAction.SEND_QUOTATION,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
        )
        if not allowed:
            raise ConflictError(reason or "Action not allowed", code="INVALID_TRANSITION")

        from_status = sub.status
        sub.status = SubscriptionStatus.QUOTATION.value
        sub.quotation_date = today

        validity_days = (
            sub.template.validity_days
            if sub.template
            else settings.SUBSCRIPTION_DEFAULT_VALIDITY_DAYS
        )
        sub.valid_until = today + timedelta(days=validity_days)
        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.STATUS_CHANGED,
            from_status=from_status,
            to_status=sub.status,
            actor_user_id=actor_user_id,
            reason="Quotation generated and sent",
            metadata={
                "quotation_date": today.isoformat(),
                "valid_until": sub.valid_until.isoformat(),
            },
        )

        if send_email and sub.customer.email:
            portal_url = (
                f"{settings.FRONTEND_URL}/portal/subscriptions/{sub.id}"
                if sub.customer.user_id
                else None
            )
            email_service.enqueue(
                session=session,
                to_email=sub.customer.email,
                template="quotation_sent",
                subject=f"Quotation {sub.number} from Brightloop Software",
                context={
                    "customer_name": sub.customer.name,
                    "number": sub.number,
                    "plan_name": sub.plan.name,
                    "billing_period": sub.plan.billing_period.capitalize(),
                    "valid_until": sub.valid_until.isoformat(),
                    "currency": settings.DEFAULT_CURRENCY,
                    "grand_total": f"{sub.grand_total:.2f}",
                    "portal_url": portal_url,
                },
            )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.quotation_sent",
            entity_type="subscription",
            entity_id=str(sub.id),
            metadata={"valid_until": sub.valid_until.isoformat(), "email_sent": send_email},
        )

        return self.get_subscription(session, sub.id)

    def extend_validity(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        new_valid_until: date,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        if sub.status != SubscriptionStatus.QUOTATION.value:
            raise ConflictError(
                f"Validity can only be extended in Quotation status (current: {sub.status})",
                code="INVALID_TRANSITION",
            )
        if new_valid_until < today:
            raise ValidationError(
                message="New validity date cannot be in the past",
                details=[
                    f"Date {new_valid_until.isoformat()} is before today ({today.isoformat()})"
                ],
            )

        old_valid_until = sub.valid_until
        sub.valid_until = new_valid_until
        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.VALIDITY_EXTENDED,
            actor_user_id=actor_user_id,
            reason="Validity extended by staff",
            metadata={
                "old_valid_until": old_valid_until.isoformat() if old_valid_until else None,
                "new_valid_until": new_valid_until.isoformat(),
            },
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.validity_extended",
            entity_type="subscription",
            entity_id=str(sub.id),
            metadata={"new_valid_until": new_valid_until.isoformat()},
        )
        return self.get_subscription(session, sub.id)

    def confirm_subscription(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        allowed, reason = check_action_allowed(
            action=SubscriptionAction.CONFIRM,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
        )
        if not allowed:
            raise ConflictError(reason or "Action not allowed", code="INVALID_TRANSITION")

        from_status = sub.status
        sub.status = SubscriptionStatus.CONFIRMED.value
        sub.confirmed_at = self.clock.now()

        # Re-compute snapshot totals
        subtotal, disc_total, tax_tot, grand_tot = self._calculate_estimate(
            session=session,
            plan_id=sub.plan_id,
            lines=sub.lines,
            on_date=today,
        )
        sub.subtotal = subtotal
        sub.discount_total = disc_total
        sub.tax_total = tax_tot
        sub.grand_total = grand_tot
        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.STATUS_CHANGED,
            from_status=from_status,
            to_status=sub.status,
            actor_user_id=actor_user_id,
            reason="Customer accepted quotation / order confirmed",
        )

        if settings.NOTIFY_CUSTOMER_ON_LIFECYCLE and sub.customer.email:
            email_service.enqueue(
                session=session,
                to_email=sub.customer.email,
                template="subscription_confirmed",
                subject=f"Subscription {sub.number} Confirmed",
                context={
                    "customer_name": sub.customer.name,
                    "number": sub.number,
                    "plan_name": sub.plan.name,
                    "start_date": sub.start_date.isoformat(),
                    "expiry_date": sub.expiry_date.isoformat(),
                    "currency": settings.DEFAULT_CURRENCY,
                    "grand_total": f"{sub.grand_total:.2f}",
                },
            )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.confirmed",
            entity_type="subscription",
            entity_id=str(sub.id),
        )
        return self.get_subscription(session, sub.id)

    def activate_subscription(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        allowed, reason = check_action_allowed(
            action=SubscriptionAction.ACTIVATE,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
        )
        if not allowed:
            raise ConflictError(reason or "Action not allowed", code="INVALID_TRANSITION")

        from_status = sub.status
        sub.status = SubscriptionStatus.ACTIVE.value
        sub.activated_at = self.clock.now()
        sub.next_billing_date = sub.start_date
        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.STATUS_CHANGED,
            from_status=from_status,
            to_status=sub.status,
            actor_user_id=actor_user_id,
            reason="Subscription activated",
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.activated",
            entity_type="subscription",
            entity_id=str(sub.id),
        )
        return self.get_subscription(session, sub.id)

    def pause_subscription(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        allowed, reason = check_action_allowed(
            action=SubscriptionAction.PAUSE,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
        )
        if not allowed:
            raise ConflictError(
                reason or "Action not allowed",
                code="PLAN_NOT_PAUSABLE"
                if "does not allow pausing" in (reason or "")
                else "INVALID_TRANSITION",
            )

        sub.is_paused = True
        sub.paused_at = self.clock.now()
        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.PAUSED,
            actor_user_id=actor_user_id,
            reason="Subscription paused by staff",
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.paused",
            entity_type="subscription",
            entity_id=str(sub.id),
        )
        return self.get_subscription(session, sub.id)

    def resume_subscription(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        allowed, reason = check_action_allowed(
            action=SubscriptionAction.RESUME,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
        )
        if not allowed:
            raise ConflictError(reason or "Action not allowed", code="INVALID_TRANSITION")

        sub.is_paused = False
        sub.paused_at = None

        # If next_billing_date < today, set it to today (no catch-up billing for paused time)
        if sub.next_billing_date and sub.next_billing_date < today:
            sub.next_billing_date = today

        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.RESUMED,
            actor_user_id=actor_user_id,
            reason="Subscription resumed by staff",
            metadata={
                "next_billing_date": sub.next_billing_date.isoformat()
                if sub.next_billing_date
                else None
            },
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.resumed",
            entity_type="subscription",
            entity_id=str(sub.id),
        )
        return self.get_subscription(session, sub.id)

    def close_subscription(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        reason: str,
        close_note: str | None = None,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        allowed, dis_reason = check_action_allowed(
            action=SubscriptionAction.CLOSE,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
        )
        if not allowed:
            code = (
                "PLAN_NOT_CLOSABLE"
                if "does not permit early closure" in (dis_reason or "")
                else "INVALID_TRANSITION"
            )
            raise ConflictError(dis_reason or "Action not allowed", code=code)

        from_status = sub.status
        sub.status = SubscriptionStatus.CLOSED.value
        sub.closed_at = self.clock.now()
        sub.close_reason = reason
        sub.close_note = close_note
        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.STATUS_CHANGED,
            from_status=from_status,
            to_status=sub.status,
            actor_user_id=actor_user_id,
            reason=f"Subscription closed: {reason}",
            metadata={"close_reason": reason, "close_note": close_note},
        )

        if settings.NOTIFY_CUSTOMER_ON_LIFECYCLE and sub.customer.email:
            email_service.enqueue(
                session=session,
                to_email=sub.customer.email,
                template="subscription_closed",
                subject=f"Subscription {sub.number} Closed",
                context={
                    "customer_name": sub.customer.name,
                    "number": sub.number,
                    "plan_name": sub.plan.name,
                    "close_reason": reason,
                    "closed_at": sub.closed_at.strftime("%B %d, %Y"),
                },
            )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.closed",
            entity_type="subscription",
            entity_id=str(sub.id),
            metadata={"reason": reason, "close_note": close_note},
        )
        return self.get_subscription(session, sub.id)

    def cancel_subscription(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        reason: str,
        close_note: str | None = None,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        allowed, dis_reason = check_action_allowed(
            action=SubscriptionAction.CANCEL,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
        )
        if not allowed:
            raise ConflictError(dis_reason or "Action not allowed", code="INVALID_TRANSITION")

        from_status = sub.status
        sub.status = SubscriptionStatus.CLOSED.value
        sub.closed_at = self.clock.now()
        sub.close_reason = reason or "cancelled"
        sub.close_note = close_note
        session.add(sub)

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.STATUS_CHANGED,
            from_status=from_status,
            to_status=sub.status,
            actor_user_id=actor_user_id,
            reason=f"Subscription cancelled: {reason}",
            metadata={"close_reason": reason, "close_note": close_note},
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.cancelled",
            entity_type="subscription",
            entity_id=str(sub.id),
            metadata={"reason": reason},
        )
        return self.get_subscription(session, sub.id)

    def renew_subscription(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        open_renewals = subscription_repo.count_open_renewals(session, sub.id)
        allowed, dis_reason = check_action_allowed(
            action=SubscriptionAction.RENEW,
            status=SubscriptionStatus(sub.status),
            plan=sub.plan,
            sub=sub,
            today=today,
            open_renewals_count=open_renewals,
        )
        if not allowed:
            code = (
                "PLAN_NOT_RENEWABLE"
                if "is not renewable" in (dis_reason or "")
                else "INVALID_TRANSITION"
            )
            raise ConflictError(dis_reason or "Action not allowed", code=code)

        # Compute new duration & dates
        duration = sub.expiry_date - sub.start_date
        new_start_date = sub.expiry_date + timedelta(days=1)
        new_expiry_date = new_start_date + duration

        # Re-resolve lines with CURRENT catalog unit prices
        renewed_lines_data: list[dict[str, Any]] = []
        for line in sub.lines:
            prod = line.product
            var_objs = list(line.selected_variants)
            new_unit_price = compute_unit_price(
                product=prod, selected_variants=var_objs, override=None
            )
            renewed_lines_data.append(
                {
                    "product_id": line.product_id,
                    "variant_ids": [v.id for v in var_objs],
                    "quantity": line.quantity,
                    "unit_price": new_unit_price,
                    "sort_order": line.sort_order,
                }
            )

        new_number = subscription_repo.generate_number(session)
        subtotal, disc_total, tax_tot, grand_tot = self._calculate_estimate(
            session=session,
            plan_id=sub.plan_id,
            lines=renewed_lines_data,
            on_date=today,
        )

        new_sub = subscription_repo.create(
            session=session,
            number=new_number,
            customer_id=sub.customer_id,
            plan_id=sub.plan_id,
            start_date=new_start_date,
            expiry_date=new_expiry_date,
            payment_term_id=sub.payment_term_id,
            template_id=sub.template_id,
            renewal_of_id=sub.id,
            notes=f"Renewal of {sub.number}",
            subtotal=subtotal,
            discount_total=disc_total,
            tax_total=tax_tot,
            grand_total=grand_tot,
        )

        for ln in renewed_lines_data:
            subscription_repo.create_line(
                session=session,
                subscription_id=new_sub.id,
                product_id=ln["product_id"],
                quantity=ln["quantity"],
                unit_price=ln["unit_price"],
                sort_order=ln["sort_order"],
                variant_ids=ln["variant_ids"],
            )

        # Log renewed on original
        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.RENEWED,
            actor_user_id=actor_user_id,
            reason=f"Renewed as new draft subscription {new_sub.number}",
            metadata={"new_subscription_id": str(new_sub.id), "new_number": new_sub.number},
        )

        # Log created on new
        subscription_repo.create_event(
            session=session,
            subscription_id=new_sub.id,
            type=SubscriptionEventType.CREATED,
            from_status=None,
            to_status=SubscriptionStatus.DRAFT.value,
            actor_user_id=actor_user_id,
            reason=f"Created as renewal of {sub.number}",
            metadata={"renewal_of_number": sub.number, "renewal_of_id": str(sub.id)},
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.renewed",
            entity_type="subscription",
            entity_id=str(sub.id),
            metadata={"new_subscription_id": str(new_sub.id), "new_number": new_sub.number},
        )

        return self.get_subscription(session, new_sub.id)

    def change_lines(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        new_lines: list[dict[str, Any]],
        reason: str,
        actor_user_id: uuid.UUID | None = None,
    ) -> Subscription:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        today = self.clock.today()

        if sub.status not in (SubscriptionStatus.CONFIRMED.value, SubscriptionStatus.ACTIVE.value):
            raise ConflictError(
                f"Lines can only be changed in Confirmed or Active states (current: {sub.status})",
                code="INVALID_TRANSITION",
            )
        if not reason or not reason.strip():
            raise ValidationError("Reason is required when changing subscription lines")

        # Capture before state
        before_lines = [
            {
                "product_id": str(line.product_id),
                "quantity": line.quantity,
                "unit_price": str(line.unit_price),
            }
            for line in sub.lines
        ]

        # Validate minimum quantity and active products
        min_qty = sub.plan.min_quantity
        for ln in new_lines:
            qty = ln.get("quantity", 1)
            if qty < min_qty:
                raise ValidationError(
                    f"Line quantity ({qty}) must be at least the plan minimum ({min_qty})"
                )

        # Clear existing lines via relationship
        sub.lines.clear()
        session.flush()

        # Insert new lines with snapshot unit price
        for idx, ln in enumerate(new_lines):
            prod_id = ln["product_id"]
            prod = product_repo.get_by_id(session, prod_id)
            if not prod or not prod.is_active:
                raise ValidationError(f"Product {prod_id} is inactive or does not exist")

            var_ids = ln.get("variant_ids", [])
            var_objs = (
                [product_repo.get_variant_by_id(session, vid) for vid in var_ids] if var_ids else []
            )
            unit_price = ln.get("unit_price")
            if unit_price is None:
                unit_price = compute_unit_price(
                    product=prod, selected_variants=var_objs, override=ln.get("unit_price_override")
                )

            subscription_repo.create_line(
                session=session,
                subscription_id=sub.id,
                product_id=prod_id,
                quantity=max(1, ln.get("quantity", 1)),
                unit_price=unit_price,
                sort_order=ln.get("sort_order", idx),
                variant_ids=var_ids,
            )

        # Re-compute snapshot totals
        subtotal, disc_total, tax_tot, grand_tot = self._calculate_estimate(
            session=session,
            plan_id=sub.plan_id,
            lines=new_lines,
            on_date=today,
        )
        sub.subtotal = subtotal
        sub.discount_total = disc_total
        sub.tax_total = tax_tot
        sub.grand_total = grand_tot
        session.flush()
        session.expire(sub, ["lines"])

        after_lines = [
            {
                "product_id": str(ln["product_id"]),
                "quantity": ln.get("quantity", 1),
                "unit_price": str(ln.get("unit_price", "0.00")),
            }
            for ln in new_lines
        ]

        subscription_repo.create_event(
            session=session,
            subscription_id=sub.id,
            type=SubscriptionEventType.LINES_CHANGED,
            actor_user_id=actor_user_id,
            reason=reason.strip(),
            metadata={"before": before_lines, "after": after_lines},
        )

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.lines_changed",
            entity_type="subscription",
            entity_id=str(sub.id),
            metadata={"reason": reason.strip(), "new_grand_total": str(grand_tot)},
        )
        return self.get_subscription(session, sub.id)

    def delete_draft(
        self,
        session: Session,
        subscription_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
    ) -> None:
        sub = self.get_subscription(session, subscription_id, for_update=True)
        if sub.status != SubscriptionStatus.DRAFT.value:
            raise ConflictError(
                f"Only Draft subscriptions can be deleted permanently (current: {sub.status})",
                code="INVALID_TRANSITION",
            )

        number = sub.number
        subscription_repo.delete_draft(session, sub)

        audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="subscription.deleted",
            entity_type="subscription",
            entity_id=str(subscription_id),
            metadata={"number": number},
        )

    def get_allowed_actions(
        self, session: Session, subscription: Subscription
    ) -> list[ActionCapability]:
        open_renewals = subscription_repo.count_open_renewals(session, subscription.id)
        return get_all_allowed_actions(
            status=SubscriptionStatus(subscription.status),
            plan=subscription.plan,
            sub=subscription,
            clock=self.clock,
            open_renewals_count=open_renewals,
        )


subscription_service = SubscriptionService()
