"""
Authentication endpoints:
- Registration (Customer only)
- Login / Logout / Logout-all
- Silent Refresh with rotation and reuse detection
- Password Reset flow (no user enumeration)
- Email Verification flow
- Staff Invitation acceptance & token inspection
"""

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import (
    clear_auth_cookies,
    get_current_user,
    set_auth_cookies,
    verify_csrf_origin,
)
from app.core.errors import AuthenticationError
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AcceptInviteRequest,
    ForgotPasswordRequest,
    InviteValidationResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.schemas.user import UserResponse
from app.services.auth_service import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _extract_client_info(request: Request) -> tuple[str | None, str | None]:
    user_agent = request.headers.get("user-agent")
    ip = request.client.host if request.client else None
    return user_agent, ip


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new customer account",
)
def register(
    data: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user_agent, ip = _extract_client_info(request)
    user, access_token, refresh_token = auth_service.register_customer(
        session=db,
        email=data.email,
        password=data.password,
        full_name=data.full_name,
        company_name=data.company_name,
        phone=data.phone,
        user_agent=user_agent,
        ip=ip,
    )
    db.commit()

    set_auth_cookies(response, refresh_token, user.role.value)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=900,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate user and issue session tokens",
)
def login(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user_agent, ip = _extract_client_info(request)
    user, access_token, refresh_token = auth_service.login(
        session=db,
        email=data.email,
        password=data.password,
        user_agent=user_agent,
        ip=ip,
    )
    db.commit()

    set_auth_cookies(response, refresh_token, user.role.value)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=900,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Rotate refresh token and issue new access token",
)
def refresh(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(None),
    db: Session = Depends(get_db),
) -> TokenResponse:
    # CSRF defense: verify Origin or Referer header
    verify_csrf_origin(request)

    if not refresh_token:
        raise AuthenticationError("Refresh token missing from cookie")

    user_agent, ip = _extract_client_info(request)
    user, access_token, new_refresh_token = auth_service.refresh(
        session=db,
        raw_refresh_token=refresh_token,
        user_agent=user_agent,
        ip=ip,
    )
    db.commit()

    set_auth_cookies(response, new_refresh_token, user.role.value)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=900,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke current session and clear auth cookies",
)
def logout(
    request: Request,
    response: Response,
    refresh_token: str | None = Cookie(None),
    db: Session = Depends(get_db),
) -> MessageResponse:
    verify_csrf_origin(request)
    _, ip = _extract_client_info(request)

    auth_service.logout(
        session=db,
        raw_refresh_token=refresh_token,
        ip=ip,
    )
    db.commit()

    clear_auth_cookies(response)
    return MessageResponse(message="Successfully signed out")


@router.post(
    "/logout-all",
    response_model=MessageResponse,
    summary="Revoke all active sessions across all devices for current user",
)
def logout_all(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    verify_csrf_origin(request)
    _, ip = _extract_client_info(request)

    auth_service.logout_all(
        session=db,
        user_id=current_user.id,
        ip=ip,
    )
    db.commit()

    clear_auth_cookies(response)
    return MessageResponse(message="Successfully signed out of all devices")


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request a password reset email (No user enumeration)",
)
def forgot_password(
    data: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _, ip = _extract_client_info(request)
    auth_service.forgot_password(
        session=db,
        email=data.email,
        ip=ip,
    )
    db.commit()

    # Always return identical 202 message
    return MessageResponse(
        message=(
            "If an account exists with this email address, a password reset link has been sent."
        ),
        status="accepted",
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Complete password reset using secure token",
)
def reset_password(
    data: ResetPasswordRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _, ip = _extract_client_info(request)
    auth_service.reset_password(
        session=db,
        raw_token=data.token,
        new_password=data.new_password,
        ip=ip,
    )
    db.commit()

    clear_auth_cookies(response)
    return MessageResponse(
        message="Password reset successfully. You may now log in with your new password."
    )


@router.post(
    "/verify-email",
    response_model=MessageResponse,
    summary="Verify user email address using token",
)
def verify_email(
    data: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    _, ip = _extract_client_info(request)
    auth_service.verify_email(
        session=db,
        raw_token=data.token,
        ip=ip,
    )
    db.commit()

    return MessageResponse(message="Email address verified successfully.")


@router.post(
    "/resend-verification",
    response_model=MessageResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Resend verification email to current user",
)
def resend_verification(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    _, ip = _extract_client_info(request)
    auth_service.resend_verification(
        session=db,
        user=current_user,
        ip=ip,
    )
    db.commit()

    return MessageResponse(
        message="If your email is unverified, a new verification link has been sent.",
        status="accepted",
    )


@router.get(
    "/invite/{token}",
    response_model=InviteValidationResponse,
    summary="Validate an invitation token and return masked details",
)
def inspect_invite(
    token: str,
    db: Session = Depends(get_db),
) -> InviteValidationResponse:
    details = auth_service.validate_invite_token(session=db, raw_token=token)
    return InviteValidationResponse(
        email=details["email"],
        role=details["role"],
        full_name=details.get("full_name"),
    )


@router.post(
    "/accept-invite",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Accept staff invitation, set password, and log in",
)
def accept_invite(
    data: AcceptInviteRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> TokenResponse:
    user_agent, ip = _extract_client_info(request)
    user, access_token, refresh_token = auth_service.accept_invite(
        session=db,
        raw_token=data.token,
        full_name=data.full_name,
        password=data.password,
        user_agent=user_agent,
        ip=ip,
    )
    db.commit()

    set_auth_cookies(response, refresh_token, user.role.value)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=900,
        user=UserResponse.model_validate(user),
    )
