"""
User account management endpoints (/me):
- GET /me: Current authenticated user profile
- PATCH /me: Update user name and customer profile details
- POST /me/change-password: Change password and revoke other sessions
"""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import MessageResponse
from app.schemas.user import ChangePasswordRequest, UpdateMeRequest, UserResponse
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
