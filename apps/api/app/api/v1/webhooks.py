from typing import Any

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.stripe_service import stripe_service

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


@router.post("/stripe", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(None, alias="stripe-signature"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Public Stripe webhook endpoint.
    Verifies raw body against STRIPE_WEBHOOK_SECRET.
    Returns 200 quickly on verified events.
    """
    body = await request.body()
    result = stripe_service.handle_webhook(
        db=db,
        payload_bytes=body,
        sig_header=stripe_signature,
    )
    return result
