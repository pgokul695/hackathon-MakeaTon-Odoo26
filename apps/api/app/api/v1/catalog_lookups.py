from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.permissions import Permission
from app.db.session import get_db
from app.schemas.catalog_lookups import CatalogLookupsResponse
from app.services.catalog_service import catalog_service

router = APIRouter(prefix="/catalog", tags=["Catalog - Lookups"])


@router.get(
    "/lookups",
    response_model=CatalogLookupsResponse,
    summary="Get lightweight catalog lookups (active products, plans, taxes) for comboboxes",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_READ))],
)
def get_catalog_lookups(
    db: Session = Depends(get_db),
) -> CatalogLookupsResponse:
    return catalog_service.get_lookups(db)
