from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_permissions
from app.core.permissions import Permission
from app.db.session import get_db
from app.schemas.pricing import PricingPreviewRequest, PricingPreviewResponse
from app.services.pricing_service import pricing_service

router = APIRouter(prefix="/pricing", tags=["Catalog - Pricing Engine"])


@router.post(
    "/preview",
    response_model=PricingPreviewResponse,
    summary="Preview pricing calculations for draft quotation lines and plan",
    dependencies=[Depends(require_permissions(Permission.PRODUCT_READ))],
)
def preview_pricing(
    request: PricingPreviewRequest,
    db: Session = Depends(get_db),
) -> PricingPreviewResponse:
    return pricing_service.preview_pricing(db, request)
