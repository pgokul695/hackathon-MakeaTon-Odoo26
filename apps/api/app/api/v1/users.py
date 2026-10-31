"""
User account management endpoints (/me):
- GET /me: Current authenticated user profile
- PATCH /me: Update user name and customer profile details
- POST /me/change-password: Change password and revoke other sessions
"""

import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_keyset_params, require_verified_user
from app.api.v1.subscriptions import _build_subscription_detail, _to_subscription_item
from app.core.clock import Clock, get_clock
from app.core.errors import NotFoundError
from app.core.pagination import KeysetParams, KeysetResponse
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.subscription import SubscriptionDetailResponse, SubscriptionItem
from app.schemas.user import ChangePasswordRequest, UpdateMeRequest, UserResponse
from app.services.subscription_service import subscription_service
from app.services.user_service import user_service

router = APIRouter(tags=["User Profile"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user details and profile",
)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update current user full name and customer company/phone/address",
)
def update_me(
    data: UpdateMeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    updated = user_service.update_profile(
        session=db,
        user=current_user,
        full_name=data.full_name,
        company_name=data.company_name,
        phone=data.phone,
        billing_address=data.billing_address,
        tax_id=data.tax_id,
    )
    db.commit()
    db.refresh(updated)
    return UserResponse.model_validate(updated)


@router.post(
    "/me/change-password",
    response_model=MessageResponse,
    summary="Change password and revoke other device sessions",
)
def change_password(
    data: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    ip = request.client.host if request.client else None
    user_service.change_password(
        session=db,
        user=current_user,
        current_password=data.current_password,
        new_password=data.new_password,
        ip=ip,
    )
    db.commit()

    return MessageResponse(
        message="Password updated successfully. Other device sessions have been signed out."
    )


@router.get(
    "/me/subscriptions",
    response_model=KeysetResponse[SubscriptionItem],
    summary="Get subscriptions owned by the current customer",
)
def get_my_subscriptions(
    params: KeysetParams = Depends(get_keyset_params),
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> KeysetResponse[SubscriptionItem]:
    if not current_user.customer:
        return KeysetResponse(
            items=[],
            next_cursor=None,
            has_more=False,
        )

    page = subscription_service.list_subscriptions(
        session=db,
        params=params,
        customer_id=current_user.customer.id,
    )
    return KeysetResponse(
        items=[_to_subscription_item(s, clock) for s in page.items],
        next_cursor=page.next_cursor,
        has_more=page.has_more,
    )


@router.get(
    "/me/subscriptions/{subscription_id}",
    response_model=SubscriptionDetailResponse,
    summary="Get subscription detail owned by the current customer",
)
def get_my_subscription_detail(
    subscription_id: uuid.UUID,
    clock: Clock = Depends(get_clock),
    current_user: User = Depends(require_verified_user),
    db: Session = Depends(get_db),
) -> SubscriptionDetailResponse:
    if not current_user.customer:
        raise NotFoundError("Subscription not found")

    sub = subscription_service.get_subscription(db, subscription_id)
    if sub.customer_id != current_user.customer.id:
        # Security requirement: another customer's id returns 404, not 403
        raise NotFoundError("Subscription not found")

    return _build_subscription_detail(sub, db, clock)
