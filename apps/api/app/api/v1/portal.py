import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_current_user, get_db, get_keyset_params
from app.api.v1.invoices import _to_invoice_response, _to_payment_response, _to_summary_item
from app.api.v1.users import _build_subscription_detail
from app.core.clock import Clock
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams
from app.models.customer import Customer
from app.models.invoice import Invoice, InvoiceStatus
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.user import User
from app.repositories.invoice_repo import invoice_repo
from app.repositories.payment_repo import payment_repo
from app.schemas.invoice import InvoiceListResponse, InvoiceResponse
from app.schemas.payment import PaymentLinkResponse, PaymentListResponse
from app.schemas.portal import (
    CustomerProfileResponse,
    CustomerProfileUpdateRequest,
    PortalSummaryResponse,
    SubscriptionActionReasonRequest,
)
from app.schemas.subscription import SubscriptionDetailResponse
from app.services.pdf_service import pdf_service
from app.services.stripe_service import stripe_service
from app.services.subscription_service import subscription_service

router = APIRouter(tags=["Customer Portal"])


def _require_linked_customer(user: User) -> Customer:
    if not user.customer:
        raise NotFoundError("Your user account is not linked to an active customer profile")
    return user.customer


# =========================================================================
# Portal Overview / Summary (Workstream B1)
# =========================================================================


@router.get("/portal/summary", response_model=PortalSummaryResponse)
def get_portal_summary(
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PortalSummaryResponse:
    if not current_user.customer:
        return PortalSummaryResponse()

    cust_id = current_user.customer.id
    today = clock.today()

    # Active subscriptions count
    sub_count_stmt = select(func.count(Subscription.id)).where(
        Subscription.customer_id == cust_id,
        Subscription.status == SubscriptionStatus.ACTIVE.value,
        Subscription.is_paused.is_(False),
    )
    active_subs_count = db.execute(sub_count_stmt).scalar() or 0

    # Next invoice estimate & date
    next_sub_stmt = (
        select(Subscription)
        .where(
            Subscription.customer_id == cust_id,
            Subscription.status == SubscriptionStatus.ACTIVE.value,
            Subscription.next_billing_date.isnot(None),
        )
        .order_by(Subscription.next_billing_date.asc())
    )
    next_sub = db.execute(next_sub_stmt).scalars().first()
    next_date = next_sub.next_billing_date if next_sub else None
    next_estimate = f"{next_sub.grand_total:.2f}" if next_sub else None

    # Outstanding amount & overdue count on invoices
    inv_stmt = select(
        func.coalesce(func.sum(Invoice.amount_due), Decimal("0.00")).label("outstanding"),
        func.count(Invoice.id)
        .filter(
            Invoice.due_date < today,
            Invoice.amount_due > 0,
        )
        .label("overdue_count"),
    ).where(
        Invoice.customer_id == cust_id,
        Invoice.status == InvoiceStatus.CONFIRMED.value,
    )
    inv_row = db.execute(inv_stmt).one()
    outstanding = inv_row[0]
    overdue_count = inv_row[1]

    # Recent payments
    pay_page = payment_repo.list_payments(
        db=db,
        params=KeysetParams(limit=5),
        customer_id=cust_id,
    )

    return PortalSummaryResponse(
        active_subscriptions_count=active_subs_count,
        outstanding_amount=f"{outstanding:.2f}",
        overdue_count=overdue_count,
        next_invoice_date=next_date,
        next_invoice_estimate=next_estimate,
        recent_payments=[_to_payment_response(p) for p in pay_page.items],
    )


# =========================================================================
# Subscriptions Actions for Customer (Workstream B1)
# =========================================================================


@router.post(
    "/me/subscriptions/{id}/accept-quotation",
    response_model=SubscriptionDetailResponse,
)
def accept_quotation(
    id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscriptionDetailResponse:
    customer = _require_linked_customer(current_user)
    sub = subscription_service.get_subscription(db, id)
    if sub.customer_id != customer.id:
        raise NotFoundError("Subscription not found")

    updated_sub = subscription_service.confirm_subscription(
        session=db,
        subscription_id=id,
        actor_user_id=current_user.id,
    )
    return _build_subscription_detail(updated_sub, db, clock)


@router.post(
    "/me/subscriptions/{id}/pause",
    response_model=SubscriptionDetailResponse,
)
def pause_my_subscription(
    id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscriptionDetailResponse:
    customer = _require_linked_customer(current_user)
    sub = subscription_service.get_subscription(db, id)
    if sub.customer_id != customer.id:
        raise NotFoundError("Subscription not found")

    updated_sub = subscription_service.pause_subscription(
        session=db,
        subscription_id=id,
        actor_user_id=current_user.id,
    )
    return _build_subscription_detail(updated_sub, db, clock)


@router.post(
    "/me/subscriptions/{id}/resume",
    response_model=SubscriptionDetailResponse,
)
def resume_my_subscription(
    id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscriptionDetailResponse:
    customer = _require_linked_customer(current_user)
    sub = subscription_service.get_subscription(db, id)
    if sub.customer_id != customer.id:
        raise NotFoundError("Subscription not found")

    updated_sub = subscription_service.resume_subscription(
        session=db,
        subscription_id=id,
        actor_user_id=current_user.id,
    )
    return _build_subscription_detail(updated_sub, db, clock)


@router.post(
    "/me/subscriptions/{id}/close",
    response_model=SubscriptionDetailResponse,
)
def close_my_subscription(
    id: uuid.UUID,
    payload: SubscriptionActionReasonRequest,
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscriptionDetailResponse:
    customer = _require_linked_customer(current_user)
    sub = subscription_service.get_subscription(db, id)
    if sub.customer_id != customer.id:
        raise NotFoundError("Subscription not found")

    updated_sub = subscription_service.close_subscription(
        session=db,
        subscription_id=id,
        reason=payload.reason,
        close_note=payload.note,
        actor_user_id=current_user.id,
    )
    return _build_subscription_detail(updated_sub, db, clock)


@router.post(
    "/me/subscriptions/{id}/renew",
    response_model=SubscriptionDetailResponse,
)
def renew_my_subscription(
    id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscriptionDetailResponse:
    customer = _require_linked_customer(current_user)
    sub = subscription_service.get_subscription(db, id)
    if sub.customer_id != customer.id:
        raise NotFoundError("Subscription not found")

    updated_sub = subscription_service.renew_subscription(
        session=db,
        subscription_id=id,
        actor_user_id=current_user.id,
    )
    return _build_subscription_detail(updated_sub, db, clock)


# =========================================================================
# Invoices for Customer (Drafts hidden, 404 on other customer's invoices)
# =========================================================================


@router.get("/me/invoices", response_model=InvoiceListResponse)
def get_my_invoices(
    params: KeysetParams = Depends(get_keyset_params),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceListResponse:
    if not current_user.customer:
        return InvoiceListResponse(items=[], next_cursor=None, has_more=False)

    page = invoice_repo.list_invoices(
        db=db,
        params=params,
        customer_id=current_user.customer.id,
    )
    # Draft invoices are strictly NEVER visible in customer portal
    visible_items = [inv for inv in page.items if inv.status != InvoiceStatus.DRAFT.value]

    return InvoiceListResponse(
        items=[_to_summary_item(inv) for inv in visible_items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.get("/me/invoices/{id}", response_model=InvoiceResponse)
def get_my_invoice_detail(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceResponse:
    customer = _require_linked_customer(current_user)
    inv = invoice_repo.get_by_id(db, id)
    # 404 if not found, wrong customer, or draft
    if not inv or inv.customer_id != customer.id or inv.status == InvoiceStatus.DRAFT.value:
        raise NotFoundError("Invoice not found")
    return _to_invoice_response(inv)


@router.get("/me/invoices/{id}/pdf")
def get_my_invoice_pdf(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    customer = _require_linked_customer(current_user)
    inv = invoice_repo.get_by_id(db, id)
    if not inv or inv.customer_id != customer.id or inv.status == InvoiceStatus.DRAFT.value:
        raise NotFoundError("Invoice not found")

    pdf_bytes = pdf_service.generate_invoice_pdf(inv)
    filename = f"invoice_{inv.number or 'invoice'}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/me/invoices/{id}/payment-link", response_model=PaymentLinkResponse)
def get_or_create_my_invoice_payment_link(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaymentLinkResponse:
    """
    Self-service payment link retrieval for customer portal "Pay now" button.
    Returns existing active link or creates one for the current amount_due.
    """
    customer = _require_linked_customer(current_user)
    inv = invoice_repo.get_by_id(db, id)
    if not inv or inv.customer_id != customer.id or inv.status == InvoiceStatus.DRAFT.value:
        raise NotFoundError("Invoice not found")

    link = stripe_service.create_or_get_payment_link(db, id, user_id=current_user.id)
    return PaymentLinkResponse(
        id=link.id,
        invoice_id=link.invoice_id,
        url=link.url,
        amount=f"{link.amount:.2f}",
        currency=link.currency,
        active=link.active,
        created_at=link.created_at,
    )


# =========================================================================
# Payments for Customer (Read-only history)
# =========================================================================


@router.get("/me/payments", response_model=PaymentListResponse)
def get_my_payments(
    params: KeysetParams = Depends(get_keyset_params),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaymentListResponse:
    if not current_user.customer:
        return PaymentListResponse(items=[], next_cursor=None, has_more=False)

    page = payment_repo.list_payments(
        db=db,
        params=params,
        customer_id=current_user.customer.id,
    )
    return PaymentListResponse(
        items=[_to_payment_response(p) for p in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


# =========================================================================
# Profile for Customer
# =========================================================================


@router.get("/me/profile", response_model=CustomerProfileResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user),
) -> CustomerProfileResponse:
    customer = _require_linked_customer(current_user)
    return CustomerProfileResponse(
        id=customer.id,
        name=customer.name,
        email=customer.email,
        phone=customer.phone,
        company_name=customer.company_name,
        tax_id=customer.tax_id,
        billing_address=customer.billing_address,
    )


@router.patch("/me/profile", response_model=CustomerProfileResponse)
def update_my_profile(
    payload: CustomerProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CustomerProfileResponse:
    customer = _require_linked_customer(current_user)
    if payload.name is not None:
        customer.name = payload.name
    if payload.phone is not None:
        customer.phone = payload.phone
    if payload.company_name is not None:
        customer.company_name = payload.company_name
    if payload.tax_id is not None:
        customer.tax_id = payload.tax_id
    if payload.billing_address is not None:
        customer.billing_address = payload.billing_address

    db.add(customer)
    db.flush()
    return CustomerProfileResponse(
        id=customer.id,
        name=customer.name,
        email=customer.email,
        phone=customer.phone,
        company_name=customer.company_name,
        tax_id=customer.tax_id,
        billing_address=customer.billing_address,
    )
