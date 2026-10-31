from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permissions
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams, get_keyset_params
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.plan import BillingPeriod, PlanAvailability
from app.models.user import User
from app.repositories import plan_repo
from app.schemas.plan import PlanCreate, PlanListResponse, PlanResponse, PlanUpdate
from app.services.catalog_service import catalog_service

router = APIRouter(prefix="/plans", tags=["Catalog - Plans"])


@router.get(
    "",
    response_model=PlanListResponse,
    summary="List plans with keyset pagination, filters, and search",
    dependencies=[Depends(require_permissions(Permission.PLAN_READ))],
)
def list_plans(
    q: str | None = Query(None, description="Search term for plan name"),
    billing_period: BillingPeriod | None = Query(None, description="Filter by billing period"),
    availability: PlanAvailability | None = Query(None, description="Filter derived availability"),
    is_active: bool | None = Query(None, description="Filter active status"),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
) -> PlanListResponse:
    page = plan_repo.list_plans(
        session=db,
        params=params,
        q=q,
        billing_period=billing_period,
        availability=availability,
        is_active=is_active,
    )
    return PlanListResponse(
        items=[PlanResponse.model_validate(p) for p in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post(
    "",
    response_model=PlanResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new subscription plan",
    dependencies=[Depends(require_permissions(Permission.PLAN_WRITE))],
)
def create_plan(
    data: PlanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlanResponse:
    plan = catalog_service.create_plan(
        session=db,
        actor_id=current_user.id,
        name=data.name,
        billing_period=data.billing_period,
        price=data.price,
        description=data.description,
        min_quantity=data.min_quantity,
        available_from=data.available_from,
        available_to=data.available_to,
        auto_close=data.auto_close,
        closable=data.closable,
        pausable=data.pausable,
        renewable=data.renewable,
    )
    return PlanResponse.model_validate(plan)


@router.get(
    "/{id}",
    response_model=PlanResponse,
    summary="Get plan details by ID",
    dependencies=[Depends(require_permissions(Permission.PLAN_READ))],
)
def get_plan(
    id: UUID,
    db: Session = Depends(get_db),
) -> PlanResponse:
    plan = plan_repo.get_by_id(db, id)
    if not plan:
        raise NotFoundError(f"Plan '{id}' not found")
    return PlanResponse.model_validate(plan)


@router.patch(
    "/{id}",
    response_model=PlanResponse,
    summary="Update plan fields",
    dependencies=[Depends(require_permissions(Permission.PLAN_WRITE))],
)
def update_plan(
    id: UUID,
    data: PlanUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlanResponse:
    plan = catalog_service.update_plan(
        session=db,
        actor_id=current_user.id,
        plan_id=id,
        name=data.name,
        description=data.description,
        price=data.price,
        billing_period=data.billing_period,
        min_quantity=data.min_quantity,
        available_from=data.available_from,
        available_to=data.available_to,
        auto_close=data.auto_close,
        closable=data.closable,
        pausable=data.pausable,
        renewable=data.renewable,
    )
    return PlanResponse.model_validate(plan)


@router.post(
    "/{id}/archive",
    response_model=PlanResponse,
    summary="Archive plan",
    dependencies=[Depends(require_permissions(Permission.PLAN_WRITE))],
)
def archive_plan(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlanResponse:
    plan = catalog_service.archive_plan(db, current_user.id, id)
    return PlanResponse.model_validate(plan)


@router.post(
    "/{id}/restore",
    response_model=PlanResponse,
    summary="Restore archived plan",
    dependencies=[Depends(require_permissions(Permission.PLAN_WRITE))],
)
def restore_plan(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlanResponse:
    plan = catalog_service.restore_plan(db, current_user.id, id)
    return PlanResponse.model_validate(plan)
