import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_keyset_params, require_permissions
from app.core.pagination import KeysetParams, KeysetResponse
from app.core.permissions import Permission
from app.models.customer import Customer
from app.models.user import User
from app.schemas.customer import (
    CustomerCreateRequest,
    CustomerPortalInviteResponse,
    CustomerResponse,
    CustomerUpdateRequest,
)
from app.schemas.subscription import SubscriptionItem
from app.services.customer_service import customer_service
from app.services.subscription_service import subscription_service

router = APIRouter(prefix="/customers", tags=["Customers"])


def _to_customer_response(c: Customer) -> CustomerResponse:
    return CustomerResponse(
        id=c.id,
        name=c.name,
        company_name=c.company_name,
        email=c.email,
        phone=c.phone,
        billing_address=c.billing_address,
        tax_id=c.tax_id,
        notes=c.notes,
        user_id=c.user_id,
        is_active=c.is_active,
        created_by=c.created_by,
        created_at=c.created_at,
        updated_at=c.updated_at,
        has_portal_login=c.user_id is not None,
    )


@router.get(
    "",
    response_model=KeysetResponse[CustomerResponse],
    dependencies=[Depends(require_permissions(Permission.CUSTOMER_READ))],
)
def list_customers(
    q: str | None = Query(None, description="Search by name, company, email, or phone"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    has_portal_login: bool | None = Query(None, description="Filter by portal user account link"),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
) -> KeysetResponse[CustomerResponse]:
    page = customer_service.list_customers(
        session=db,
        params=params,
        is_active=is_active,
        has_portal_login=has_portal_login,
        q=q,
    )
    return KeysetResponse(
        items=[_to_customer_response(c) for c in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_customer(
    payload: CustomerCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.CUSTOMER_WRITE)),
) -> CustomerResponse:
    customer = customer_service.create_customer(
        session=db,
        name=payload.name,
        email=payload.email,
        company_name=payload.company_name,
        phone=payload.phone,
        billing_address=payload.billing_address,
        tax_id=payload.tax_id,
        notes=payload.notes,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _to_customer_response(customer)


@router.get(
    "/{customer_id}",
    response_model=CustomerResponse,
    dependencies=[Depends(require_permissions(Permission.CUSTOMER_READ))],
)
def get_customer(
    customer_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> CustomerResponse:
    customer = customer_service.get_customer(db, customer_id)
    return _to_customer_response(customer)


@router.patch(
    "/{customer_id}",
    response_model=CustomerResponse,
)
def update_customer(
    customer_id: uuid.UUID,
    payload: CustomerUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.CUSTOMER_WRITE)),
) -> CustomerResponse:
    customer = customer_service.update_customer(
        session=db,
        customer_id=customer_id,
        name=payload.name,
        email=payload.email,
        company_name=payload.company_name,
        phone=payload.phone,
        billing_address=payload.billing_address,
        tax_id=payload.tax_id,
        notes=payload.notes,
        actor_user_id=current_user.id,
    )
    db.commit()
    return _to_customer_response(customer)


@router.delete(
    "/{customer_id}",
    response_model=CustomerResponse,
)
@router.post(
    "/{customer_id}/archive",
    response_model=CustomerResponse,
)
def archive_customer(
    customer_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.CUSTOMER_WRITE)),
) -> CustomerResponse:
    customer = customer_service.archive_customer(db, customer_id, actor_user_id=current_user.id)
    db.commit()
    return _to_customer_response(customer)


@router.post(
    "/{customer_id}/restore",
    response_model=CustomerResponse,
)
def restore_customer(
    customer_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.CUSTOMER_WRITE)),
) -> CustomerResponse:
    customer = customer_service.restore_customer(db, customer_id, actor_user_id=current_user.id)
    db.commit()
    return _to_customer_response(customer)


@router.get(
    "/{customer_id}/subscriptions",
    response_model=KeysetResponse[SubscriptionItem],
    dependencies=[Depends(require_permissions(Permission.CUSTOMER_READ))],
)
def get_customer_subscriptions(
    customer_id: uuid.UUID,
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
) -> KeysetResponse[SubscriptionItem]:
    # Ensure customer exists
    customer_service.get_customer(db, customer_id)
    page = subscription_service.list_subscriptions(
        session=db,
        params=params,
        customer_id=customer_id,
    )
    items = [
        SubscriptionItem(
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
        )
        for s in page.items
    ]
    return KeysetResponse(
        items=items,
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post(
    "/{customer_id}/portal-invitation",
    response_model=CustomerPortalInviteResponse,
    status_code=status.HTTP_201_CREATED,
)
def send_portal_invitation(
    customer_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.CUSTOMER_WRITE)),
) -> CustomerPortalInviteResponse:
    res = customer_service.send_portal_invitation(db, customer_id, actor_user_id=current_user.id)
    db.commit()
    return CustomerPortalInviteResponse(**res)
