from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permissions
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams, get_keyset_params
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.tax import TaxScope
from app.models.user import User
from app.repositories import tax_repo
from app.schemas.tax import TaxCreate, TaxListResponse, TaxResponse, TaxUpdate
from app.services.catalog_service import catalog_service

router = APIRouter(prefix="/taxes", tags=["Catalog - Taxes"])


@router.get(
    "",
    response_model=TaxListResponse,
    summary="List taxes with keyset pagination, filters, and search",
    dependencies=[Depends(require_permissions(Permission.TAX_READ))],
)
def list_taxes(
    q: str | None = Query(None, description="Search term for tax name"),
    scope: TaxScope | None = Query(None, description="Filter by tax scope"),
    is_active: bool | None = Query(None, description="Filter active status"),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
) -> TaxListResponse:
    page = tax_repo.list_taxes(
        session=db,
        params=params,
        q=q,
        scope=scope,
        is_active=is_active,
    )
    return TaxListResponse(
        items=[TaxResponse.model_validate(t) for t in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post(
    "",
    response_model=TaxResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new tax",
    dependencies=[Depends(require_permissions(Permission.TAX_WRITE))],
)
def create_tax(
    data: TaxCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaxResponse:
    tax = catalog_service.create_tax(
        session=db,
        actor_id=current_user.id,
        name=data.name,
        rate_percent=data.rate_percent,
        price_included=data.price_included,
        scope=data.scope,
        product_types=data.product_types,
        specific_product_ids=data.specific_product_ids,
    )
    return TaxResponse.model_validate(tax)


@router.get(
    "/{id}",
    response_model=TaxResponse,
    summary="Get tax details by ID",
    dependencies=[Depends(require_permissions(Permission.TAX_READ))],
)
def get_tax(
    id: UUID,
    db: Session = Depends(get_db),
) -> TaxResponse:
    tax = tax_repo.get_by_id(db, id)
    if not tax:
        raise NotFoundError(f"Tax '{id}' not found")
    return TaxResponse.model_validate(tax)


@router.patch(
    "/{id}",
    response_model=TaxResponse,
    summary="Update tax fields",
    dependencies=[Depends(require_permissions(Permission.TAX_WRITE))],
)
def update_tax(
    id: UUID,
    data: TaxUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaxResponse:
    tax = catalog_service.update_tax(
        session=db,
        actor_id=current_user.id,
        tax_id=id,
        name=data.name,
        rate_percent=data.rate_percent,
        price_included=data.price_included,
        scope=data.scope,
        product_types=data.product_types,
        specific_product_ids=data.specific_product_ids,
    )
    return TaxResponse.model_validate(tax)


@router.post(
    "/{id}/archive",
    response_model=TaxResponse,
    summary="Archive tax",
    dependencies=[Depends(require_permissions(Permission.TAX_WRITE))],
)
def archive_tax(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaxResponse:
    tax = catalog_service.archive_tax(db, current_user.id, id)
    return TaxResponse.model_validate(tax)


@router.post(
    "/{id}/restore",
    response_model=TaxResponse,
    summary="Restore archived tax",
    dependencies=[Depends(require_permissions(Permission.TAX_WRITE))],
)
def restore_tax(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaxResponse:
    tax = catalog_service.restore_tax(db, current_user.id, id)
    return TaxResponse.model_validate(tax)
