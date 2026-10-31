import uuid
from datetime import date, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_clock, get_db, get_keyset_params, require_permissions
from app.api.v1.invoices import _to_summary_item
from app.core.clock import Clock
from app.core.pagination import KeysetParams
from app.core.permissions import Permission
from app.models.invoice import InvoiceStatus
from app.models.user import User
from app.repositories.invoice_repo import invoice_repo
from app.schemas.invoice import InvoiceListResponse
from app.services.dashboard_service import dashboard_service
from app.services.reminder_service import reminder_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard & Metrics"])


@router.get("/overview")
def get_dashboard_overview(
    preset: str = Query("this_month"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    plan_id: uuid.UUID | None = Query(None),
    customer_id: uuid.UUID | None = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> dict[str, Any]:
    c_start, c_end, p_start, p_end = dashboard_service.get_date_range(
        preset=preset,
        start=date_from,
        end=date_to,
    )
    return dashboard_service.get_overview(
        db=db,
        date_from=c_start,
        date_to=c_end,
        prev_from=p_start,
        prev_to=p_end,
        plan_id=plan_id,
        customer_id=customer_id,
    )


@router.get("/revenue-timeseries")
def get_revenue_timeseries(
    preset: str = Query("this_month"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    granularity: str = Query("day"),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> list[dict[str, Any]]:
    c_start, c_end, _, _ = dashboard_service.get_date_range(
        preset=preset,
        start=date_from,
        end=date_to,
    )
    return dashboard_service.get_revenue_timeseries(
        db=db,
        date_from=c_start,
        date_to=c_end,
        granularity=granularity,
    )


@router.get("/mrr-timeseries")
def get_mrr_timeseries(
    preset: str = Query("this_month"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> list[dict[str, Any]]:
    c_start, c_end, _, _ = dashboard_service.get_date_range(
        preset=preset,
        start=date_from,
        end=date_to,
    )
    # Using revenue timeseries with MRR normalization
    return dashboard_service.get_revenue_timeseries(
        db=db,
        date_from=c_start,
        date_to=c_end,
        granularity="day",
    )


@router.get("/payments-by-method")
def get_payments_by_method(
    preset: str = Query("this_month"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> dict[str, Any]:
    c_start, c_end, _, _ = dashboard_service.get_date_range(
        preset=preset,
        start=date_from,
        end=date_to,
    )
    from app.repositories.payment_repo import payment_repo

    return payment_repo.get_summary(db=db, date_from=c_start, date_to=c_end)


@router.get("/invoice-funnel")
def get_invoice_funnel(
    preset: str = Query("this_month"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> dict[str, Any]:
    c_start, c_end, _, _ = dashboard_service.get_date_range(
        preset=preset,
        start=date_from,
        end=date_to,
    )
    return invoice_repo.get_summary(db=db, date_from=c_start, date_to=c_end)


@router.get("/ageing")
def get_ageing_buckets(
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> list[dict[str, Any]]:
    return dashboard_service.get_ageing_buckets(db=db)


@router.get("/plan-mix")
def get_plan_mix(
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> list[dict[str, Any]]:
    return dashboard_service.get_plan_mix(db=db)


@router.get("/top-customers")
def get_top_customers(
    preset: str = Query("this_month"),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    limit: int = Query(5, ge=1, le=50),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> list[dict[str, Any]]:
    c_start, c_end, _, _ = dashboard_service.get_date_range(
        preset=preset,
        start=date_from,
        end=date_to,
    )
    return dashboard_service.get_top_customers(
        db=db,
        date_from=c_start,
        date_to=c_end,
        limit=limit,
    )


@router.get("/upcoming-renewals")
def get_upcoming_renewals(
    days: int = Query(30, ge=1, le=365),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> list[dict[str, Any]]:
    return dashboard_service.get_upcoming_renewals(db=db, days=days, limit=limit)


@router.get("/overdue-invoices", response_model=InvoiceListResponse)
def get_overdue_invoices(
    params: KeysetParams = Depends(get_keyset_params),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
    _user: User = Depends(require_permissions(Permission.REPORT_READ)),
) -> InvoiceListResponse:
    today = clock.today()
    page = invoice_repo.list_invoices(
        db=db,
        params=params,
        status=InvoiceStatus.CONFIRMED.value,
        date_to=today - timedelta(days=1),
    )
    # Only return invoices with amount_due > 0
    overdue_items = [inv for inv in page.items if inv.amount_due > 0]
    return InvoiceListResponse(
        items=[_to_summary_item(inv) for inv in overdue_items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post("/invoices/{id}/reminder", status_code=status.HTTP_200_OK)
def send_invoice_manual_reminder(
    id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INVOICE_SEND)),
) -> dict[str, str]:
    reminder_service.send_manual_reminder(db=db, invoice_id=id, user_id=current_user.id)
    return {"status": "sent"}
