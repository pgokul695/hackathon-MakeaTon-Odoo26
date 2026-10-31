import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_keyset_params, require_permissions
from app.core.clock import Clock, get_clock
from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.pagination import KeysetParams, KeysetResponse
from app.core.permissions import Permission
from app.domain.pricing.engine import compute_unit_price
from app.domain.subscription.state_machine import (
    SubscriptionStatus,
)
from app.models.subscription import Subscription
from app.models.user import User
from app.repositories.product_repo import product_repo
from app.repositories.subscription_repo import subscription_repo
from app.schemas.customer import CustomerSummary
from app.schemas.payment_term import PaymentTermResponse
from app.schemas.plan import PlanItem
from app.schemas.pricing import PricingPreviewLine, PricingPreviewRequest
from app.schemas.product import ProductVariantItem
from app.schemas.subscription import (
    ActionCapabilityResponse,
    SubscriptionActionReasonRequest,
    SubscriptionChangeLinesRequest,
    SubscriptionCountsResponse,
    SubscriptionCreateRequest,
    SubscriptionDetailResponse,
    SubscriptionEventResponse,
    SubscriptionExtendValidityRequest,
    SubscriptionItem,
    SubscriptionLineCreateRequest,
    SubscriptionLineResponse,
    SubscriptionSendQuotationRequest,
    SubscriptionUpdateRequest,
)
from app.services.pricing_service import pricing_service
from app.services.subscription_service import subscription_service

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


def _to_subscription_item(s: Subscription, clock: Clock) -> SubscriptionItem:
    today = clock.today()
    quotation_expired = (
        s.status == SubscriptionStatus.QUOTATION.value
        and s.valid_until is not None
        and today > s.valid_until
    )
    past_expiry = (
        s.status == SubscriptionStatus.ACTIVE.value
        and s.expiry_date is not None
        and today > s.expiry_date
    )
    return SubscriptionItem(
        id=s.id,
        number=s.number,
        customer_id=s.customer_id,
        customer_name=s.customer.name,
        customer_company=s.customer.company_name,
        plan_id=s.plan_id,
        plan_name=s.plan.name,
        billing_period=s.plan.billing_period,
        status=s.status,
        is_paused=s.is_paused,
        start_date=s.start_date.isoformat(),
        expiry_date=s.expiry_date.isoformat(),
        next_billing_date=s.next_billing_date.isoformat() if s.next_billing_date else None,
        subtotal=str(s.subtotal),
        discount_total=str(s.discount_total),
        tax_total=str(s.tax_total),
        grand_total=str(s.grand_total),
        created_at=s.created_at,
        quotation_expired=quotation_expired,
        past_expiry=past_expiry,
    )


@router.get(
    "",
    response_model=KeysetResponse[SubscriptionItem],
    dependencies=[Depends(require_permissions(Permission.SUBSCRIPTION_READ))],
)
def list_subscriptions(
    customer_id: uuid.UUID | None = Query(None, description="Filter by customer"),
    plan_id: uuid.UUID | None = Query(None, description="Filter by plan"),
    status: str | None = Query(
        None, description="Filter by status (draft, quotation, confirmed, active, closed)"
    ),
    is_paused: bool | None = Query(None, description="Filter by paused status"),
    expiring_within_days: int | None = Query(None, description="Expiring within N days"),
    past_expiry: bool | None = Query(None, description="Active past expiry date"),
    quotation_expired: bool | None = Query(None, description="Quotation validity expired"),
    created_from: date | None = Query(None),
    created_to: date | None = Query(None),
    start_from: date | None = Query(None),
    start_to: date | None = Query(None),
    expiry_from: date | None = Query(None),
    expiry_to: date | None = Query(None),
    q: str | None = Query(None, description="Search by number or customer name/company"),
    params: KeysetParams = Depends(get_keyset_params),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> KeysetResponse[SubscriptionItem]:
    page = subscription_service.list_subscriptions(
        session=db,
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
    )
    return KeysetResponse(
        items=[_to_subscription_item(s, clock) for s in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.get(
    "/counts",
    response_model=SubscriptionCountsResponse,
    dependencies=[Depends(require_permissions(Permission.SUBSCRIPTION_READ))],
)
def get_subscription_status_counts(
    customer_id: uuid.UUID | None = Query(None),
    db: Session = Depends(get_db),
) -> SubscriptionCountsResponse:
    counts = subscription_service.get_status_counts(session=db, customer_id=customer_id)
    return SubscriptionCountsResponse(**counts)


@router.post(
    "",
    response_model=SubscriptionDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_subscription(
    payload: SubscriptionCreateRequest,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    lines_data = [ln.model_dump() for ln in payload.lines] if payload.lines else None
    sub = subscription_service.create_subscription(
        session=db,
        customer_id=payload.customer_id,
        start_date=payload.start_date,
        expiry_date=payload.expiry_date,
        payment_term_id=payload.payment_term_id,
        plan_id=payload.plan_id,
        template_id=payload.template_id,
        notes=payload.notes,
        lines=lines_data,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.get(
    "/{subscription_id}",
    response_model=SubscriptionDetailResponse,
    dependencies=[Depends(require_permissions(Permission.SUBSCRIPTION_READ))],
)
def get_subscription(
    subscription_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> SubscriptionDetailResponse:
    sub = subscription_service.get_subscription(db, subscription_id)
    return _build_subscription_detail(sub, db, clock)


@router.patch(
    "/{subscription_id}",
    response_model=SubscriptionDetailResponse,
)
def update_subscription(
    subscription_id: uuid.UUID,
    payload: SubscriptionUpdateRequest,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.get_subscription(db, subscription_id, for_update=True)
    if sub.status not in (SubscriptionStatus.DRAFT.value, SubscriptionStatus.QUOTATION.value):
        raise ConflictError(
            f"Base terms can only be edited in Draft or Quotation status (current: {sub.status})",
            code="INVALID_TRANSITION",
        )

    if payload.start_date is not None:
        sub.start_date = payload.start_date
    if payload.expiry_date is not None:
        if payload.expiry_date <= sub.start_date:
            raise ValidationError("Expiry date must be strictly after start date")
        sub.expiry_date = payload.expiry_date
    if payload.payment_term_id is not None:
        sub.payment_term_id = payload.payment_term_id
    if payload.notes is not None:
        sub.notes = payload.notes.strip() if payload.notes else None

    db.add(sub)
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.delete(
    "/{subscription_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_subscription(
    subscription_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> None:
    subscription_service.delete_draft(db, subscription_id, actor_user_id=current_user.id)
    db.commit()


# ------------------------------------------------------------------------------
# Action Endpoints
# ------------------------------------------------------------------------------


@router.post(
    "/{subscription_id}/send-quotation",
    response_model=SubscriptionDetailResponse,
)
def send_quotation(
    subscription_id: uuid.UUID,
    payload: SubscriptionSendQuotationRequest = SubscriptionSendQuotationRequest(),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_CONFIRM)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.send_quotation(
        session=db,
        subscription_id=subscription_id,
        send_email=payload.send_email,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/extend-validity",
    response_model=SubscriptionDetailResponse,
)
def extend_validity(
    subscription_id: uuid.UUID,
    payload: SubscriptionExtendValidityRequest,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.extend_validity(
        session=db,
        subscription_id=subscription_id,
        new_valid_until=payload.target_valid_until,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/confirm",
    response_model=SubscriptionDetailResponse,
)
def confirm_subscription(
    subscription_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_CONFIRM)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.confirm_subscription(
        session=db,
        subscription_id=subscription_id,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/activate",
    response_model=SubscriptionDetailResponse,
)
def activate_subscription(
    subscription_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_CONFIRM)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.activate_subscription(
        session=db,
        subscription_id=subscription_id,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/close",
    response_model=SubscriptionDetailResponse,
)
def close_subscription(
    subscription_id: uuid.UUID,
    payload: SubscriptionActionReasonRequest,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_CLOSE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.close_subscription(
        session=db,
        subscription_id=subscription_id,
        reason=payload.reason,
        close_note=payload.close_note,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/cancel",
    response_model=SubscriptionDetailResponse,
)
def cancel_subscription(
    subscription_id: uuid.UUID,
    payload: SubscriptionActionReasonRequest,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_CLOSE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.cancel_subscription(
        session=db,
        subscription_id=subscription_id,
        reason=payload.reason,
        close_note=payload.close_note,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/pause",
    response_model=SubscriptionDetailResponse,
)
def pause_subscription(
    subscription_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.pause_subscription(
        session=db,
        subscription_id=subscription_id,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/resume",
    response_model=SubscriptionDetailResponse,
)
def resume_subscription(
    subscription_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.resume_subscription(
        session=db,
        subscription_id=subscription_id,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.post(
    "/{subscription_id}/renew",
    response_model=SubscriptionDetailResponse,
)
def renew_subscription(
    subscription_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    new_sub = subscription_service.renew_subscription(
        session=db,
        subscription_id=subscription_id,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(new_sub, db, clock)


@router.post(
    "/{subscription_id}/change-lines",
    response_model=SubscriptionDetailResponse,
)
def change_lines(
    subscription_id: uuid.UUID,
    payload: SubscriptionChangeLinesRequest,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.change_lines(
        session=db,
        subscription_id=subscription_id,
        new_lines=[ln.model_dump() for ln in payload.lines],
        reason=payload.reason,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _build_subscription_detail(sub, db, clock)


# ------------------------------------------------------------------------------
# Lines CRUD (Draft & Quotation)
# ------------------------------------------------------------------------------


@router.post(
    "/{subscription_id}/lines",
    response_model=SubscriptionDetailResponse,
)
def add_line(
    subscription_id: uuid.UUID,
    payload: SubscriptionLineCreateRequest,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.get_subscription(db, subscription_id, for_update=True)
    if sub.status not in (SubscriptionStatus.DRAFT.value, SubscriptionStatus.QUOTATION.value):
        raise ConflictError(
            f"Individual lines can only be added directly in Draft or Quotation states. "
            f"Use 'change-lines' in {sub.status}.",
            code="INVALID_TRANSITION",
        )

    prod = product_repo.get_by_id(db, payload.product_id)
    if not prod or not prod.is_active:
        raise NotFoundError("Product not found or inactive")

    var_objs = [product_repo.get_variant_by_id(db, vid) for vid in payload.variant_ids]
    unit_price = compute_unit_price(
        product=prod, selected_variants=var_objs, override=payload.unit_price_override
    )

    subscription_repo.create_line(
        session=db,
        subscription_id=sub.id,
        product_id=payload.product_id,
        quantity=max(1, payload.quantity),
        unit_price=unit_price,
        sort_order=len(sub.lines),
        variant_ids=payload.variant_ids,
    )

    # Re-compute snapshot totals
    subtotal, disc_total, tax_tot, grand_tot = subscription_service._calculate_estimate(
        session=db,
        plan_id=sub.plan_id,
        lines=sub.lines,
        on_date=clock.today(),
    )
    sub.subtotal = subtotal
    sub.discount_total = disc_total
    sub.tax_total = tax_tot
    sub.grand_total = grand_tot
    db.add(sub)
    db.commit()
    return _build_subscription_detail(sub, db, clock)


@router.delete(
    "/{subscription_id}/lines/{line_id}",
    response_model=SubscriptionDetailResponse,
)
def delete_line(
    subscription_id: uuid.UUID,
    line_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_permissions(Permission.SUBSCRIPTION_WRITE)),
) -> SubscriptionDetailResponse:
    sub = subscription_service.get_subscription(db, subscription_id, for_update=True)
    if sub.status not in (SubscriptionStatus.DRAFT.value, SubscriptionStatus.QUOTATION.value):
        raise ConflictError(
            f"Individual lines can only be deleted directly in Draft or Quotation states. "
            f"Use 'change-lines' in {sub.status}.",
            code="INVALID_TRANSITION",
        )

    line = next((ln for ln in sub.lines if ln.id == line_id), None)
    if not line:
        raise NotFoundError(f"Line {line_id} not found on this subscription")

    db.delete(line)
    db.flush()

    subtotal, disc_total, tax_tot, grand_tot = subscription_service._calculate_estimate(
        session=db,
        plan_id=sub.plan_id,
        lines=sub.lines,
        on_date=clock.today(),
    )
    sub.subtotal = subtotal
    sub.discount_total = disc_total
    sub.tax_total = tax_tot
    sub.grand_total = grand_tot
    db.add(sub)
    db.commit()
    return _build_subscription_detail(sub, db, clock)


# ------------------------------------------------------------------------------
# Helper for building rich detail response
# ------------------------------------------------------------------------------


def _build_subscription_detail(
    sub: Subscription, session: Session, clock: Clock
) -> SubscriptionDetailResponse:
    today = clock.today()
    quotation_expired = (
        sub.status == SubscriptionStatus.QUOTATION.value
        and sub.valid_until is not None
        and today > sub.valid_until
    )
    past_expiry = (
        sub.status == SubscriptionStatus.ACTIVE.value
        and sub.expiry_date is not None
        and today > sub.expiry_date
    )

    # Calculate fresh breakdown via pure pricing engine
    preview_lines = [
        PricingPreviewLine(
            product_id=ln.product_id,
            variant_ids=[v.id for v in ln.selected_variants],
            quantity=ln.quantity,
            unit_price_override=ln.unit_price,
        )
        for ln in sub.lines
    ]

    pricing_preview = None
    if sub.lines:
        req = PricingPreviewRequest(plan_id=sub.plan_id, lines=preview_lines, on_date=today)
        pricing_preview = pricing_service.preview_pricing(session, req)

    # Build line responses with computed taxes and discounts
    line_responses: list[SubscriptionLineResponse] = []
    for idx, ln in enumerate(sub.lines):
        priced_line = (
            pricing_preview.lines[idx]
            if (pricing_preview and idx < len(pricing_preview.lines))
            else None
        )
        line_responses.append(
            SubscriptionLineResponse(
                id=ln.id,
                product_id=ln.product_id,
                product_name=ln.product.name,
                product_type=ln.product.type,
                quantity=ln.quantity,
                unit_price=str(ln.unit_price),
                subtotal=priced_line.subtotal
                if priced_line
                else f"{ln.unit_price * ln.quantity:.2f}",
                applied_discount_amount=priced_line.discount_amount if priced_line else "0.00",
                taxable_net=priced_line.taxable_net
                if priced_line
                else f"{ln.unit_price * ln.quantity:.2f}",
                tax_amount=priced_line.tax_total if priced_line else "0.00",
                gross_amount=priced_line.gross
                if priced_line
                else f"{ln.unit_price * ln.quantity:.2f}",
                taxes=priced_line.taxes if priced_line else [],
                selected_variants=[
                    ProductVariantItem(
                        id=v.id,
                        product_id=v.product_id,
                        attribute=v.attribute,
                        value=v.value,
                        extra_price=str(v.extra_price),
                        is_active=v.is_active,
                    )
                    for v in ln.selected_variants
                ],
                sort_order=ln.sort_order,
            )
        )

    # Build events timeline
    event_responses = [
        SubscriptionEventResponse(
            id=ev.id,
            type=ev.type,
            from_status=ev.from_status,
            to_status=ev.to_status,
            actor_user_id=ev.actor_user_id,
            actor_name=ev.actor.full_name
            if ev.actor
            else ("System Worker" if ev.actor_user_id is None else None),
            reason=ev.reason,
            metadata_=ev.metadata_ or {},
            created_at=ev.created_at,
        )
        for ev in sub.events
    ]

    # Evaluate context-aware allowed actions with disabled reason
    allowed_actions = [
        ActionCapabilityResponse(
            action=cap.action,
            allowed=cap.allowed,
            disabled_reason=cap.disabled_reason,
        )
        for cap in subscription_service.get_allowed_actions(session, sub)
    ]

    return SubscriptionDetailResponse(
        id=sub.id,
        number=sub.number,
        status=sub.status,
        is_paused=sub.is_paused,
        paused_at=sub.paused_at,
        start_date=sub.start_date.isoformat(),
        expiry_date=sub.expiry_date.isoformat(),
        next_billing_date=sub.next_billing_date.isoformat() if sub.next_billing_date else None,
        quotation_date=sub.quotation_date.isoformat() if sub.quotation_date else None,
        valid_until=sub.valid_until.isoformat() if sub.valid_until else None,
        confirmed_at=sub.confirmed_at,
        activated_at=sub.activated_at,
        closed_at=sub.closed_at,
        close_reason=sub.close_reason,
        close_note=sub.close_note,
        notes=sub.notes,
        template_id=sub.template_id,
        renewal_of_id=sub.renewal_of_id,
        subtotal=str(sub.subtotal),
        discount_total=str(sub.discount_total),
        tax_total=str(sub.tax_total),
        grand_total=str(sub.grand_total),
        created_at=sub.created_at,
        updated_at=sub.updated_at,
        quotation_expired=quotation_expired,
        past_expiry=past_expiry,
        customer=CustomerSummary.model_validate(sub.customer),
        plan=PlanItem.model_validate(sub.plan),
        payment_term=PaymentTermResponse.model_validate(sub.payment_term),
        plan_capabilities={
            "auto_close": sub.plan.auto_close,
            "closable": sub.plan.closable,
            "pausable": sub.plan.pausable,
            "renewable": sub.plan.renewable,
        },
        lines=line_responses,
        events=event_responses,
        allowed_actions=allowed_actions,
        pricing_breakdown=pricing_preview,
    )
