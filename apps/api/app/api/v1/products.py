from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permissions
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams, get_keyset_params
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.product import ProductType
from app.models.user import User
from app.repositories import product_repo
from app.schemas.product import (
    BulkVariantsRequest,
    ProductCreate,
    ProductListResponse,
    ProductResponse,
    ProductUpdate,
    ProductVariantCreate,
    ProductVariantResponse,
    ProductVariantUpdate,
)
from app.services.catalog_service import catalog_service

router = APIRouter(prefix="/products", tags=["Catalog - Products"])


@router.get(
    "",
    response_model=ProductListResponse,
    summary="List products with keyset pagination, filters, and search",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_READ))],
)
def list_products(
    q: str | None = Query(None, description="Search term for name or SKU"),
    type: ProductType | None = Query(None, description="Filter by product type"),
    is_active: bool | None = Query(None, description="Filter active status"),
    params: KeysetParams = Depends(get_keyset_params),
    db: Session = Depends(get_db),
) -> ProductListResponse:
    page = product_repo.list_products(
        session=db,
        params=params,
        q=q,
        product_type=type,
        is_active=is_active,
    )
    return ProductListResponse(
        items=[ProductResponse.model_validate(p) for p in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new product",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def create_product(
    data: ProductCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = catalog_service.create_product(
        session=db,
        actor_id=current_user.id,
        name=data.name,
        type=data.type,
        sales_price=data.sales_price,
        cost_price=data.cost_price,
        sku=data.sku,
        notes=data.notes,
        specific_tax_ids=data.tax_ids,
    )
    return ProductResponse.model_validate(product)


@router.get(
    "/{id}",
    response_model=ProductResponse,
    summary="Get product details by ID",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_READ))],
)
def get_product(
    id: UUID,
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = product_repo.get_by_id(db, id)
    if not product:
        raise NotFoundError(f"Product '{id}' not found")
    return ProductResponse.model_validate(product)


@router.patch(
    "/{id}",
    response_model=ProductResponse,
    summary="Update product fields",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def update_product(
    id: UUID,
    data: ProductUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = catalog_service.update_product(
        session=db,
        actor_id=current_user.id,
        product_id=id,
        name=data.name,
        sku=data.sku,
        type=data.type,
        sales_price=data.sales_price,
        cost_price=data.cost_price,
        notes=data.notes,
        specific_tax_ids=data.tax_ids,
    )
    return ProductResponse.model_validate(product)


@router.post(
    "/{id}/archive",
    response_model=ProductResponse,
    summary="Archive product (soft-delete)",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def archive_product(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = catalog_service.archive_product(db, current_user.id, id)
    return ProductResponse.model_validate(product)


@router.post(
    "/{id}/restore",
    response_model=ProductResponse,
    summary="Restore archived product",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def restore_product(
    id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductResponse:
    product = catalog_service.restore_product(db, current_user.id, id)
    return ProductResponse.model_validate(product)


# ------------------------------------------------------------------------------
# Variants
# ------------------------------------------------------------------------------


@router.post(
    "/{id}/variants",
    response_model=ProductVariantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a variant to a product",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def create_variant(
    id: UUID,
    data: ProductVariantCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductVariantResponse:
    variant = catalog_service.create_variant(
        session=db,
        actor_id=current_user.id,
        product_id=id,
        attribute=data.attribute,
        value=data.value,
        extra_price=data.extra_price,
    )
    return ProductVariantResponse.model_validate(variant)


@router.patch(
    "/{id}/variants/{variant_id}",
    response_model=ProductVariantResponse,
    summary="Update a product variant",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def update_variant(
    id: UUID,
    variant_id: UUID,
    data: ProductVariantUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductVariantResponse:
    existing = product_repo.get_variant_by_id(db, variant_id)
    if not existing or existing.product_id != id:
        raise NotFoundError(f"Variant '{variant_id}' not found for product '{id}'")
    variant = catalog_service.update_variant(
        session=db,
        actor_id=current_user.id,
        variant_id=variant_id,
        attribute=data.attribute,
        value=data.value,
        extra_price=data.extra_price,
    )
    return ProductVariantResponse.model_validate(variant)


@router.post(
    "/{id}/variants/{variant_id}/archive",
    response_model=ProductVariantResponse,
    summary="Archive product variant",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def archive_variant(
    id: UUID,
    variant_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductVariantResponse:
    existing = product_repo.get_variant_by_id(db, variant_id)
    if not existing or existing.product_id != id:
        raise NotFoundError(f"Variant '{variant_id}' not found for product '{id}'")
    variant = catalog_service.archive_variant(db, current_user.id, variant_id)
    return ProductVariantResponse.model_validate(variant)


@router.post(
    "/{id}/variants/{variant_id}/restore",
    response_model=ProductVariantResponse,
    summary="Restore product variant",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def restore_variant(
    id: UUID,
    variant_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProductVariantResponse:
    existing = product_repo.get_variant_by_id(db, variant_id)
    if not existing or existing.product_id != id:
        raise NotFoundError(f"Variant '{variant_id}' not found for product '{id}'")
    variant = catalog_service.restore_variant(db, current_user.id, variant_id)
    return ProductVariantResponse.model_validate(variant)


@router.put(
    "/{id}/variants/bulk",
    response_model=list[ProductVariantResponse],
    summary="Bulk replace all variants for a product",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_WRITE))],
)
def bulk_replace_variants(
    id: UUID,
    data: BulkVariantsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProductVariantResponse]:
    variants = catalog_service.bulk_replace_variants(
        session=db,
        actor_id=current_user.id,
        product_id=id,
        variants_in=[
            ProductVariantCreate(
                attribute=v.attribute,
                value=v.value,
                extra_price=v.extra_price,
            )
            for v in data.variants
        ],
    )
    return [ProductVariantResponse.model_validate(v) for v in variants]
