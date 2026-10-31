from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permissions
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams, get_keyset_params
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.user import User
from app.repositories import quotation_template_repo
from app.schemas.quotation_template import (
    QuotationTemplateCreate,
    QuotationTemplateListResponse,
    QuotationTemplateResponse,
    QuotationTemplateUpdate,
    TemplateLineCreate,
    TemplateLineReorderRequest,
    TemplateLineResponse,
    TemplateLineUpdate,
)
from app.services.catalog_service import catalog_service

router = APIRouter(prefix="/quotation-templates", tags=["Catalog - Quotation Templates"])


@router.get(
    "",
    response_model=QuotationTemplateListResponse,
    summary="List quotation templates with keyset pagination, filters, and search",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_READ))],
)
def list_quotation_templates(
    q: str | None = Query(None, description="Search term for template name"),
    is_active: bool | None = Query(None, description="Filter active status"),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
) -> QuotationTemplateListResponse:
    page = quotation_template_repo.list_templates(
        session=db,
        params=params,
        q=q,
        is_active=is_active,
    )
    return QuotationTemplateListResponse(
        items=[QuotationTemplateResponse.model_validate(t) for t in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post(
    "",
    response_model=QuotationTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new quotation template",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def create_quotation_template(
    data: QuotationTemplateCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuotationTemplateResponse:
    template = catalog_service.create_template(
        session=db,
        actor_id=current_user.id,
        name=data.name,
        plan_id=data.plan_id,
        validity_days=data.validity_days,
        description=data.description,
    )
    if data.lines:
        for idx, line in enumerate(data.lines):
            catalog_service.add_template_line(
                session=db,
                actor_id=current_user.id,
                template_id=template.id,
                product_id=line.product_id,
                quantity=line.quantity,
                unit_price_override=line.unit_price_override,
                sort_order=line.sort_order or idx,
                variant_ids=line.variant_ids,
            )
        db.refresh(template)

    return QuotationTemplateResponse.model_validate(template)


@router.get(
    "/{id}",
    response_model=QuotationTemplateResponse,
    summary="Get quotation template details by ID",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_READ))],
)
def get_quotation_template(
    id: UUID,
    db: Session = Depends(get_db),
) -> QuotationTemplateResponse:
    template = quotation_template_repo.get_by_id(db, id)
    if not template:
        raise NotFoundError(f"Quotation template '{id}' not found")
    return QuotationTemplateResponse.model_validate(template)


@router.patch(
    "/{id}",
    response_model=QuotationTemplateResponse,
    summary="Update quotation template fields",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def update_quotation_template(
    id: UUID,
    data: QuotationTemplateUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuotationTemplateResponse:
    template = catalog_service.update_template(
        session=db,
        actor_id=current_user.id,
        template_id=id,
        name=data.name,
        plan_id=data.plan_id,
        validity_days=data.validity_days,
        description=data.description,
    )
    return QuotationTemplateResponse.model_validate(template)


@router.post(
    "/{id}/archive",
    response_model=QuotationTemplateResponse,
    summary="Archive quotation template",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def archive_quotation_template(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuotationTemplateResponse:
    template = catalog_service.archive_template(db, current_user.id, id)
    return QuotationTemplateResponse.model_validate(template)


@router.post(
    "/{id}/restore",
    response_model=QuotationTemplateResponse,
    summary="Restore archived quotation template",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def restore_quotation_template(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuotationTemplateResponse:
    template = catalog_service.restore_template(db, current_user.id, id)
    return QuotationTemplateResponse.model_validate(template)


@router.post(
    "/{id}/duplicate",
    response_model=QuotationTemplateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Duplicate a quotation template with its lines",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def duplicate_quotation_template(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuotationTemplateResponse:
    duplicated = catalog_service.duplicate_template(db, current_user.id, id)
    return QuotationTemplateResponse.model_validate(duplicated)


# ------------------------------------------------------------------------------
# Lines CRUD & Reordering
# ------------------------------------------------------------------------------


@router.post(
    "/{id}/lines",
    response_model=TemplateLineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a line item to quotation template",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def add_template_line(
    id: UUID,
    data: TemplateLineCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TemplateLineResponse:
    line = catalog_service.add_template_line(
        session=db,
        actor_id=current_user.id,
        template_id=id,
        product_id=data.product_id,
        quantity=data.quantity,
        unit_price_override=data.unit_price_override,
        sort_order=data.sort_order,
        variant_ids=data.variant_ids,
    )
    # Refresh to load relations
    line = quotation_template_repo.get_line_by_id(db, line.id) or line
    return TemplateLineResponse.model_validate(line)


@router.patch(
    "/{id}/lines/{line_id}",
    response_model=TemplateLineResponse,
    summary="Update a template line",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def update_template_line(
    id: UUID,
    line_id: UUID,
    data: TemplateLineUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TemplateLineResponse:
    existing = quotation_template_repo.get_line_by_id(db, line_id)
    if not existing or existing.template_id != id:
        raise NotFoundError(f"Line '{line_id}' not found for template '{id}'")
    line = catalog_service.update_template_line(
        session=db,
        actor_id=current_user.id,
        line_id=line_id,
        quantity=data.quantity,
        unit_price_override=data.unit_price_override,
        sort_order=data.sort_order,
        variant_ids=data.variant_ids,
    )
    line = quotation_template_repo.get_line_by_id(db, line.id) or line
    return TemplateLineResponse.model_validate(line)


@router.delete(
    "/{id}/lines/{line_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a template line",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def delete_template_line(
    id: UUID,
    line_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    existing = quotation_template_repo.get_line_by_id(db, line_id)
    if not existing or existing.template_id != id:
        raise NotFoundError(f"Line '{line_id}' not found for template '{id}'")
    catalog_service.delete_template_line(db, current_user.id, line_id)


@router.post(
    "/{id}/lines/reorder",
    response_model=list[TemplateLineResponse],
    summary="Reorder template lines",
    dependencies=[Depends(require_permissions(Permission.TEMPLATE_WRITE))],
)
def reorder_template_lines(
    id: UUID,
    data: TemplateLineReorderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TemplateLineResponse]:
    sorted_items = sorted(data.lines, key=lambda x: x.sort_order)
    line_ids = [item.id for item in sorted_items]
    lines = catalog_service.reorder_template_lines(db, current_user.id, id, line_ids)
    # Refresh lines
    refreshed_lines = [
        quotation_template_repo.get_line_by_id(db, line.id) or line for line in lines
    ]
    return [TemplateLineResponse.model_validate(line) for line in refreshed_lines]
