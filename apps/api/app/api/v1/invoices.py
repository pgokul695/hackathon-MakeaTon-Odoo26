import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_keyset_params, require_permissions
from app.core.pagination import KeysetParams
from app.core.permissions import Permission
from app.models.invoice import Invoice
from app.models.payment import Payment
from app.models.user import User
from app.repositories.invoice_repo import invoice_repo
from app.repositories.payment_repo import payment_repo
from app.schemas.invoice import (
    BulkConfirmRequest,
    BulkConfirmResponse,
    InvoiceCancelRequest,
    InvoiceEventResponse,
    InvoiceLineResponse,
    InvoiceLineTaxResponse,
    InvoiceListResponse,
    InvoiceResponse,
    InvoiceSummaryItem,
    InvoiceSummaryResponse,
    InvoiceTotalsByStatus,
)
from app.schemas.payment import PaymentCreateRequest, PaymentLinkResponse, PaymentResponse
from app.services.invoicing_service import invoicing_service
from app.services.payment_service import payment_service
from app.services.pdf_service import pdf_service
from app.services.stripe_service import stripe_service

router = APIRouter(prefix="/invoices", tags=["Invoices"])


def _to_line_response(line: Any) -> InvoiceLineResponse:
    taxes = [
        InvoiceLineTaxResponse(
            id=t.id,
            name=t.name,
            rate=str(t.rate),
            amount=f"{t.amount:.2f}",
        )
        for t in (line.taxes or [])
    ]
    return InvoiceLineResponse(
        id=line.id,
        product_id=line.product_id,
        product_variant_id=line.product_variant_id,
        description=line.description,
        quantity=str(line.quantity),
        unit_price=f"{line.unit_price:.2f}",
        subtotal=f"{line.subtotal:.2f}",
        discount_amount=f"{line.discount_amount:.2f}",
        tax_amount=f"{line.tax_amount:.2f}",
        total_amount=f"{line.total_amount:.2f}",
        position=line.position,
        taxes=taxes,
    )


def _to_event_response(ev: Any) -> InvoiceEventResponse:
    return InvoiceEventResponse(
        id=ev.id,
        event_type=ev.event_type,
        from_status=ev.from_status,
        to_status=ev.to_status,
        actor_id=ev.actor_id,
        actor_type=ev.actor_type,
        details=ev.details,
        created_at=ev.created_at,
    )


def _to_invoice_response(inv: Invoice) -> InvoiceResponse:
    lines = [_to_line_response(ln) for ln in (inv.lines or [])]
    events = [_to_event_response(e) for e in (inv.events or [])]
    return InvoiceResponse(
        id=inv.id,
        number=inv.number,
        subscription_id=inv.subscription_id,
        customer_id=inv.customer_id,
        customer_name=inv.customer_name or (inv.customer.name if inv.customer else None),
        customer_email=inv.customer_email or (inv.customer.email if inv.customer else None),
        customer_tax_id=inv.customer_tax_id,
        customer_billing_address=inv.customer_billing_address,
        status=inv.status,
        issue_date=inv.issue_date,
        due_date=inv.due_date,
        period_start=inv.period_start,
        period_end=inv.period_end,
        subtotal=f"{inv.subtotal:.2f}",
        discount_total=f"{inv.discount_total:.2f}",
        tax_total=f"{inv.tax_total:.2f}",
        grand_total=f"{inv.grand_total:.2f}",
        amount_paid=f"{inv.amount_paid:.2f}",
        amount_due=f"{inv.amount_due:.2f}",
        currency=inv.currency,
        paid_at=inv.paid_at,
        cancelled_at=inv.cancelled_at,
        cancellation_reason=inv.cancellation_reason,
        payment_link_url=inv.payment_link_url,
        notes=inv.notes,
        lines=lines,
        events=events,
        created_at=inv.created_at,
        updated_at=inv.updated_at,
    )


def _to_summary_item(inv: Invoice) -> InvoiceSummaryItem:
    return InvoiceSummaryItem(
        id=inv.id,
        number=inv.number,
        customer_id=inv.customer_id,
        customer_name=inv.customer_name or (inv.customer.name if inv.customer else None),
        customer_email=inv.customer_email or (inv.customer.email if inv.customer else None),
        subscription_id=inv.subscription_id,
        subscription_number=inv.subscription.number if inv.subscription else None,
        status=inv.status,
        issue_date=inv.issue_date,
        due_date=inv.due_date,
        period_start=inv.period_start,
        period_end=inv.period_end,
        grand_total=f"{inv.grand_total:.2f}",
        amount_paid=f"{inv.amount_paid:.2f}",
        amount_due=f"{inv.amount_due:.2f}",
        currency=inv.currency,
        payment_link_url=inv.payment_link_url,
        created_at=inv.created_at,
    )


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


@router.get("", response_model=InvoiceListResponse)
def list_invoices(
    customer_id: uuid.UUID | None = Query(None),
    subscription_id: uuid.UUID | None = Query(None),
    status: str | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    q: str | None = Query(None),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.INVOICE_READ)),
) -> InvoiceListResponse:
    page = invoice_repo.list_invoices(
        db=db,
        params=params,
        customer_id=customer_id,
        subscription_id=subscription_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
        q=q,
    )
    return InvoiceListResponse(
        items=[_to_summary_item(inv) for inv in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.get("/summary", response_model=InvoiceSummaryResponse)
def get_invoices_summary(
    customer_id: uuid.UUID | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.INVOICE_READ)),
) -> InvoiceSummaryResponse:
    raw = invoice_repo.get_summary(
        db=db,
        customer_id=customer_id,
        date_from=date_from,
        date_to=date_to,
    )
    return InvoiceSummaryResponse(
        draft=InvoiceTotalsByStatus(**raw.get("draft", {})),
        confirmed=InvoiceTotalsByStatus(**raw.get("confirmed", {})),
        paid=InvoiceTotalsByStatus(**raw.get("paid", {})),
        cancelled=InvoiceTotalsByStatus(**raw.get("cancelled", {})),
        overdue=InvoiceTotalsByStatus(**raw.get("overdue", {})),
    )


@router.get("/{id}", response_model=InvoiceResponse)
def get_invoice(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.INVOICE_READ)),
) -> InvoiceResponse:
    inv = invoicing_service.get_invoice(db, id)
    return _to_invoice_response(inv)


@router.get("/{id}/pdf")
def get_invoice_pdf(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.INVOICE_READ)),
) -> Response:
    inv = invoicing_service.get_invoice(db, id)
    pdf_bytes = pdf_service.generate_invoice_pdf(inv)
    filename = f"invoice_{inv.number or 'draft'}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.post("/{id}/confirm", response_model=InvoiceResponse)
def confirm_invoice(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INVOICE_CONFIRM)),
) -> InvoiceResponse:
    inv = invoicing_service.confirm_invoice(db, id, user_id=current_user.id)
    return _to_invoice_response(inv)


@router.post("/{id}/cancel", response_model=InvoiceResponse)
def cancel_invoice(
    id: uuid.UUID,
    payload: InvoiceCancelRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INVOICE_CANCEL)),
) -> InvoiceResponse:
    inv = invoicing_service.cancel_invoice(db, id, reason=payload.reason, user_id=current_user.id)
    return _to_invoice_response(inv)


@router.post("/bulk-confirm", response_model=BulkConfirmResponse)
def bulk_confirm_invoices(
    payload: BulkConfirmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INVOICE_CONFIRM)),
) -> BulkConfirmResponse:
    count, errors = invoicing_service.bulk_confirm(db, payload.invoice_ids, user_id=current_user.id)
    return BulkConfirmResponse(confirmed_count=count, errors=errors)


@router.post("/{id}/send", status_code=status.HTTP_200_OK)
def send_invoice(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INVOICE_SEND)),
) -> dict[str, str]:
    invoicing_service.send_invoice_email(db, id, user_id=current_user.id)
    return {"status": "queued"}


# =========================================================================
# Payments against an Invoice (Workstream A1)
# =========================================================================


@router.post("/{id}/payments", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def record_invoice_payment(
    id: uuid.UUID,
    payload: PaymentCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.PAYMENT_RECORD)),
) -> PaymentResponse:
    payment = payment_service.record_payment(
        db=db,
        invoice_id=id,
        amount=payload.amount,
        method=payload.method,
        payment_date=payload.payment_date,
        reference=payload.reference,
        note=payload.note,
        recorded_by=current_user.id,
        idempotency_key=payload.idempotency_key,
        actor_type="staff",
    )
    return _to_payment_response(payment)


@router.get("/{id}/payments", response_model=list[PaymentResponse])
def get_invoice_payments(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.PAYMENT_READ)),
) -> list[PaymentResponse]:
    _ = invoicing_service.get_invoice(db, id)
    page = payment_repo.list_payments(
        db=db,
        params=KeysetParams(limit=100),
        invoice_id=id,
    )
    return [_to_payment_response(p) for p in page.items]


# =========================================================================
# Stripe Payment Link generation & deactivation (Workstream A2)
# =========================================================================


@router.post("/{id}/payment-link", response_model=PaymentLinkResponse)
def generate_payment_link(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INVOICE_SEND)),
) -> PaymentLinkResponse:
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


@router.post("/{id}/payment-link/deactivate", status_code=status.HTTP_200_OK)
def deactivate_payment_link(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INVOICE_SEND)),
) -> dict[str, str]:
    stripe_service.deactivate_payment_link(
        db=db,
        invoice_id=id,
        user_id=current_user.id,
        reason="Deactivated manually by staff",
    )
    return {"status": "deactivated"}
