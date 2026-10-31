from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permissions
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams, get_keyset_params
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.discount import DiscountAppliesTo, DiscountStatus
from app.models.user import User
from app.repositories import discount_repo
from app.schemas.discount import (
    DiscountCreate,
    DiscountListResponse,
    DiscountResponse,
    DiscountUpdate,
)
from app.services.catalog_service import catalog_service

router = APIRouter(prefix="/discounts", tags=["Catalog - Discounts"])


@router.get(
    "",
    response_model=DiscountListResponse,
    summary="List discounts with keyset pagination, filters, and search",
    dependencies=[Depends(require_permissions(Permission.DISCOUNT_READ))],
)
def list_discounts(
    q: str | None = Query(None, description="Search term for discount name"),
    applies_to: DiscountAppliesTo | None = Query(
        None, description="Filter scope (products/subscription)"
    ),
    status: DiscountStatus | None = Query(
        None, description="Filter derived status (active/scheduled/expired/exhausted/archived)"
    ),
    is_active: bool | None = Query(None, description="Filter active status"),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
) -> DiscountListResponse:
    page = discount_repo.list_discounts(
        session=db,
        params=params,
        q=q,
        applies_to=applies_to,
        status=status,
        is_active=is_active,
    )
    return DiscountListResponse(
        items=[DiscountResponse.model_validate(d) for d in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post(
    "",
    response_model=DiscountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new discount",
    dependencies=[Depends(require_permissions(Permission.DISCOUNT_WRITE))],
)
def create_discount(
    data: DiscountCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscountResponse:
    discount = catalog_service.create_discount(
        session=db,
        actor_id=current_user.id,
        name=data.name,
        type=data.type,
        value=data.value,
        start_date=data.start_date,
        end_date=data.end_date,
        applies_to=data.applies_to,
        min_purchase_amount=data.min_purchase_amount,
        min_quantity=data.min_quantity,
        usage_limit=data.usage_limit,
        product_ids=data.product_ids,
    )
    return DiscountResponse.model_validate(discount)


@router.get(
    "/{id}",
    response_model=DiscountResponse,
    summary="Get discount details by ID",
    dependencies=[Depends(require_permissions(Permission.DISCOUNT_READ))],
)
def get_discount(
    id: UUID,
    db: Session = Depends(get_db),
) -> DiscountResponse:
    discount = discount_repo.get_by_id(db, id)
    if not discount:
        raise NotFoundError(f"Discount '{id}' not found")
    return DiscountResponse.model_validate(discount)


@router.patch(
    "/{id}",
    response_model=DiscountResponse,
    summary="Update discount fields",
    dependencies=[Depends(require_permissions(Permission.DISCOUNT_WRITE))],
)
def update_discount(
    id: UUID,
    data: DiscountUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscountResponse:
    discount = catalog_service.update_discount(
        session=db,
        actor_id=current_user.id,
        discount_id=id,
        name=data.name,
        type=data.type,
        value=data.value,
        start_date=data.start_date,
        end_date=data.end_date,
        applies_to=data.applies_to,
        min_purchase_amount=data.min_purchase_amount,
        min_quantity=data.min_quantity,
        usage_limit=data.usage_limit,
        product_ids=data.product_ids,
    )
    return DiscountResponse.model_validate(discount)


@router.post(
    "/{id}/archive",
    response_model=DiscountResponse,
    summary="Archive discount",
    dependencies=[Depends(require_permissions(Permission.DISCOUNT_WRITE))],
)
def archive_discount(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscountResponse:
    discount = catalog_service.archive_discount(db, current_user.id, id)
    return DiscountResponse.model_validate(discount)


@router.post(
    "/{id}/restore",
    response_model=DiscountResponse,
    summary="Restore archived discount",
    dependencies=[Depends(require_permissions(Permission.DISCOUNT_WRITE))],
)
def restore_discount(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscountResponse:
    discount = catalog_service.restore_discount(db, current_user.id, id)
    return DiscountResponse.model_validate(discount)
