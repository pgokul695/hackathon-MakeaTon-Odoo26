"""
Admin-only management endpoints:
- User directory listing with keyset pagination & search
- User deactivation / activation (protected from self and last admin deactivation)
- Staff invitations (create, list, resend, revoke)
"""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.errors import NotFoundError
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.invitation import InvitationResponse, InviteStaffRequest
from app.schemas.user import UserListResponse, UserResponse
from app.services.invitation_service import invitation_service
from app.services.user_service import user_service

router = APIRouter(
    prefix="/admin",
    tags=["Administration"],
    dependencies=[Depends(require_roles(UserRole.ADMIN))],
)


# ------------------------------------------------------------------------------
# Users
# ------------------------------------------------------------------------------


@router.get(
    "/users",
    response_model=UserListResponse,
    summary="List all users with keyset pagination and filtering",
)
def list_users(
    role: UserRole | None = Query(None, description="Filter by user role"),
    is_active: bool | None = Query(None, description="Filter by active status"),
    search: str | None = Query(None, description="Search by name or email"),
    cursor: datetime | None = Query(None, description="Keyset pagination cursor (created_at ISO)"),
    limit: int = Query(20, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
) -> UserListResponse:
    users, next_cursor = user_service.admin_list_users(
        session=db,
        role=role,
        is_active=is_active,
        search=search,
        cursor=cursor,
        limit=limit,
    )
    return UserListResponse(
        items=[UserResponse.model_validate(u) for u in users],
        next_cursor=next_cursor,
    )


@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="Get user details by ID",
)
def get_user(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> UserResponse:
    user = user_service.get_user_by_id(session=db, user_id=user_id)
    if not user:
        raise NotFoundError("User not found")
    return UserResponse.model_validate(user)


@router.post(
    "/users/{user_id}/deactivate",
    response_model=UserResponse,
    summary="Deactivate a user account (Protected against self and last admin)",
)
def deactivate_user(
    user_id: uuid.UUID,
    request: Request,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    ip = request.client.host if request.client else None
    target = user_service.admin_deactivate_user(
        session=db,
        admin_user=admin_user,
        target_user_id=user_id,
        ip=ip,
    )
    db.commit()
    db.refresh(target)
    return UserResponse.model_validate(target)


@router.post(
    "/users/{user_id}/activate",
    response_model=UserResponse,
    summary="Reactivate a previously deactivated user account",
)
def activate_user(
    user_id: uuid.UUID,
    request: Request,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> UserResponse:
    ip = request.client.host if request.client else None
    target = user_service.admin_activate_user(
        session=db,
        admin_user=admin_user,
        target_user_id=user_id,
        ip=ip,
    )
    db.commit()
    db.refresh(target)
    return UserResponse.model_validate(target)


# ------------------------------------------------------------------------------
# Staff Invitations
# ------------------------------------------------------------------------------


@router.post(
    "/staff/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a new staff member",
)
def invite_staff(
    data: InviteStaffRequest,
    request: Request,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InvitationResponse:
    ip = request.client.host if request.client else None
    invite = invitation_service.create_staff_invitation(
        session=db,
        admin_user=admin_user,
        email=data.email,
        full_name=data.full_name,
        ip=ip,
    )
    db.commit()
    db.refresh(invite)
    return InvitationResponse.model_validate(invite)


@router.get(
    "/staff/invitations",
    response_model=list[InvitationResponse],
    summary="List all staff invitations",
)
def list_staff_invitations(
    status: str | None = Query(None, description="Filter: pending, accepted, revoked, expired"),
    db: Session = Depends(get_db),
) -> list[InvitationResponse]:
    invites = invitation_service.list_invitations(session=db, status=status)
    return [InvitationResponse.model_validate(i) for i in invites]


@router.post(
    "/staff/invitations/{invitation_id}/resend",
    response_model=InvitationResponse,
    summary="Resend staff invitation with a renewed 7-day token",
)
def resend_staff_invitation(
    invitation_id: uuid.UUID,
    request: Request,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InvitationResponse:
    ip = request.client.host if request.client else None
    invite = invitation_service.resend_invitation(
        session=db,
        admin_user=admin_user,
        invitation_id=invitation_id,
        ip=ip,
    )
    db.commit()
    db.refresh(invite)
    return InvitationResponse.model_validate(invite)


@router.delete(
    "/staff/invitations/{invitation_id}",
    response_model=InvitationResponse,
    summary="Revoke a pending staff invitation",
)
def revoke_staff_invitation(
    invitation_id: uuid.UUID,
    request: Request,
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
) -> InvitationResponse:
    ip = request.client.host if request.client else None
    invite = invitation_service.revoke_invitation(
        session=db,
        admin_user=admin_user,
        invitation_id=invitation_id,
        ip=ip,
    )
    db.commit()
    db.refresh(invite)
    return InvitationResponse.model_validate(invite)


# ------------------------------------------------------------------------------
# Lifecycle Jobs
# ------------------------------------------------------------------------------


@router.post(
    "/jobs/lifecycle/run",
    summary="Trigger subscription lifecycle jobs (activate due, close expired)",
)
def run_lifecycle_jobs(
    _admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict:
    from app.services.lifecycle_service import lifecycle_service

    result = lifecycle_service.run_lifecycle_jobs()
    return result
