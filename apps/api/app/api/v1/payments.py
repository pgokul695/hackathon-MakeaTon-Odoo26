import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import (
    get_db,
    get_keyset_params,
    require_permissions,
    require_roles,
)
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams
from app.core.permissions import Permission
from app.models.payment import Payment, PaymentReview
from app.models.user import User, UserRole
from app.repositories.payment_repo import payment_repo
from app.schemas.payment import (
    PaymentListResponse,
    PaymentMethodSummary,
    PaymentResponse,
    PaymentReviewListResponse,
    PaymentReviewResolveRequest,
    PaymentReviewResponse,
    PaymentStatusSummary,
    PaymentSummaryResponse,
    PaymentVoidRequest,
)
from app.services.payment_service import payment_service
from app.services.stripe_service import stripe_service

router = APIRouter(prefix="/payments", tags=["Payments"])


def _to_payment_response(p: Payment) -> PaymentResponse:
    return PaymentResponse(
        id=p.id,
        invoice_id=p.invoice_id,
        invoice_number=p.invoice.number if p.invoice else None,
        customer_id=p.customer_id,
        customer_name=p.customer.name if p.customer else None,
        method=p.method,
        amount=f"{p.amount:.2f}",
        payment_date=p.payment_date,
        reference=p.reference,
        note=p.note,
        status=p.status,
        recorded_by=p.recorded_by,
        recorded_by_name=p.recorded_by_user.full_name if p.recorded_by_user else None,
        idempotency_key=p.idempotency_key,
        stripe_checkout_session_id=p.stripe_checkout_session_id,
        stripe_payment_intent_id=p.stripe_payment_intent_id,
        stripe_charge_id=p.stripe_charge_id,
        voided_at=p.voided_at,
        voided_by=p.voided_by,
        void_reason=p.void_reason,
        created_at=p.created_at,
    )


def _to_review_response(r: PaymentReview) -> PaymentReviewResponse:
    return PaymentReviewResponse(
        id=r.id,
        stripe_event_id=r.stripe_event_id,
        invoice_id=r.invoice_id,
        invoice_number=r.invoice.number if r.invoice else None,
        reason=r.reason,
        details=r.details,
        status=r.status,
        resolved_by=r.resolved_by,
        resolution_note=r.resolution_note,
        created_at=r.created_at,
        resolved_at=r.resolved_at,
    )


@router.get("", response_model=PaymentListResponse)
def list_payments(
    method: str | None = Query(None),
    status: str | None = Query(None),
    customer_id: uuid.UUID | None = Query(None),
    invoice_id: uuid.UUID | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    q: str | None = Query(None),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.PAYMENT_READ)),
) -> PaymentListResponse:
    page = payment_repo.list_payments(
        db=db,
        params=params,
        method=method,
        status=status,
        customer_id=customer_id,
        invoice_id=invoice_id,
        date_from=date_from,
        date_to=date_to,
        q=q,
    )
    return PaymentListResponse(
        items=[_to_payment_response(p) for p in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.get("/summary", response_model=PaymentSummaryResponse)
def get_payments_summary(
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.PAYMENT_READ)),
) -> PaymentSummaryResponse:
    raw = payment_repo.get_summary(db=db, date_from=date_from, date_to=date_to)
    return PaymentSummaryResponse(
        by_method=[PaymentMethodSummary(**m) for m in raw.get("by_method", [])],
        by_status=[PaymentStatusSummary(**s) for s in raw.get("by_status", [])],
        total_collected=raw.get("total_collected", "0.00"),
        total_voided=raw.get("total_voided", "0.00"),
    )


@router.get("/reviews", response_model=PaymentReviewListResponse)
def list_payment_reviews(
    status: str | None = Query(None),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.PAYMENT_READ)),
) -> PaymentReviewListResponse:
    page = payment_repo.list_payment_reviews(db=db, params=params, status=status)
    return PaymentReviewListResponse(
        items=[_to_review_response(r) for r in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post("/reviews/{id}/resolve", response_model=PaymentReviewResponse)
def resolve_payment_review(
    id: uuid.UUID,
    payload: PaymentReviewResolveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.PAYMENT_RECORD)),
) -> PaymentReviewResponse:
    review = stripe_service.resolve_payment_review(
        db=db,
        review_id=id,
        user=current_user,
        resolution_note=payload.resolution_note,
    )
    return _to_review_response(review)


@router.get("/{id}", response_model=PaymentResponse)
def get_payment(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.PAYMENT_READ)),
) -> PaymentResponse:
    payment = payment_repo.get_by_id(db, id)
    if not payment:
        raise NotFoundError(f"Payment {id} not found")
    return _to_payment_response(payment)


@router.post("/{id}/void", response_model=PaymentResponse)
def void_payment(
    id: uuid.UUID,
    payload: PaymentVoidRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> PaymentResponse:
    payment = payment_service.void_payment(
        db=db,
        payment_id=id,
        admin_user=current_user,
        void_reason=payload.reason,
    )
    return _to_payment_response(payment)
