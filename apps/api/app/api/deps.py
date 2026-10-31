"""
FastAPI route dependencies:
- Database session injection
- Authentication (JWT token extraction & user validation)
- Role-Based Access Control (RBAC) role and permission enforcement
- Customer ownership scoping helper
- CSRF verification for cookie-authenticated endpoints
- Refresh & session hint cookie management
"""

import urllib.parse
import uuid
from collections.abc import Callable
from typing import Any

from fastapi import Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.core.clock import Clock, system_clock
from app.core.config import settings
from app.core.errors import AuthenticationError, ForbiddenError
from app.core.pagination import get_keyset_params  # noqa: F401
from app.core.permissions import Permission, role_has_permission
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole
from app.repositories import user_repo

security_scheme = HTTPBearer(auto_error=False)


def get_clock() -> Clock:
    """Dependency that returns the injectable system clock."""
    return system_clock


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Extracts Bearer JWT, validates signature, ensures user is active.
    A 401 status indicates missing, expired, or invalid token, or deactivated user.
    """
    if not credentials or not credentials.credentials:
        raise AuthenticationError("Authentication required: missing Bearer token")

    try:
        payload = decode_access_token(credentials.credentials)
    except Exception:
        raise AuthenticationError("Invalid or expired access token") from None

    sub = payload.get("sub")
    if not sub:
        raise AuthenticationError("Malformed access token: missing subject claim")

    try:
        user_id = uuid.UUID(sub)
    except ValueError:
        raise AuthenticationError("Malformed access token: invalid user identifier") from None

    user = user_repo.get_by_id(db, user_id)
    if not user:
        raise AuthenticationError("User associated with token does not exist")

    if not user.is_active:
        raise AuthenticationError("User account is deactivated")

    return user


def require_roles(*allowed_roles: UserRole) -> Callable[[User], User]:
    """
    Enforces that current user belongs to at least one of the specified roles.
    Raises 403 Forbidden if not matched.
    """

    def role_dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            role_names = [r.value for r in allowed_roles]
            raise ForbiddenError(
                f"Action forbidden for role '{current_user.role.value}'. "
                f"Requires one of: {role_names}"
            )
        return current_user

    return role_dependency


def require_permissions(*permissions: str | Permission) -> Callable[[User], User]:
    """
    Enforces that current user's role possesses all required permissions.
    Raises 403 Forbidden if any permission is missing.
    """

    def perm_dependency(current_user: User = Depends(get_current_user)) -> User:
        for perm in permissions:
            perm_str = perm.value if isinstance(perm, Permission) else perm
            if not role_has_permission(current_user.role, perm_str):
                raise ForbiddenError(f"Permission denied. Required permission: '{perm_str}'")
        return current_user

    return perm_dependency


def require_verified_user(current_user: User = Depends(get_current_user)) -> User:
    """
    Enforces that the user has verified their email before accessing portal data.
    Unverified accounts never see linked customer or subscription data.
    """
    if not current_user.email_verified_at:
        raise ForbiddenError("Email verification required to access customer portal data")
    return current_user


def scope_to_owner(
    query: Select,
    current_user: User,
    owner_column: Any,
) -> Select:
    """
    Applies ownership scoping:
    - Customer: restricted strictly to rows where owner_column == current_user.id.
    - Admin & Staff: view all rows (query returned unmodified).
    """
    if current_user.role == UserRole.CUSTOMER:
        return query.where(owner_column == current_user.id)
    return query


def verify_csrf_origin(request: Request) -> None:
    """
    CSRF defense for cookie-authenticated mutating endpoints (e.g. refresh, logout).
    Verifies that Origin or Referer header matches an allowed frontend origin.
    """
    # Allow local testing / automated tools if no origin/referer provided
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")

    incoming_host: str | None = None
    if origin:
        parsed = urllib.parse.urlparse(origin)
        incoming_host = f"{parsed.scheme}://{parsed.netloc}"
    elif referer:
        parsed = urllib.parse.urlparse(referer)
        incoming_host = f"{parsed.scheme}://{parsed.netloc}"

    if incoming_host:
        allowed = list(settings.CORS_ORIGINS) if isinstance(settings.CORS_ORIGINS, list) else []
        if settings.FRONTEND_URL:
            allowed.append(settings.FRONTEND_URL)

        # Normalize allowed origins
        normalized_allowed = {
            f"{urllib.parse.urlparse(url).scheme}://{urllib.parse.urlparse(url).netloc}"
            for url in allowed
            if url
        }

        if incoming_host not in normalized_allowed:
            raise ForbiddenError(f"CSRF verification failed: Origin '{incoming_host}' not allowed")


def set_auth_cookies(
    response: Response,
    refresh_token: str,
    role: str,
) -> None:
    """
    Sets:
    1. httpOnly refresh token cookie scoped strictly to /api/v1/auth
    2. Non-sensitive session_hint cookie scoped to / (for Next.js middleware UX)
    """
    is_prod = settings.ENVIRONMENT == "production"

    # Refresh token cookie: 14 days, httpOnly, scoped to /api/v1/auth
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        max_age=14 * 86400,
        httponly=True,
        secure=is_prod,
        samesite="lax",
        path="/api/v1/auth",
    )

    # session_hint cookie: 14 days, readable by client JS / middleware, scoped to /
    response.set_cookie(
        key="session_hint",
        value=f"1:{role}",
        max_age=14 * 86400,
        httponly=False,
        secure=is_prod,
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    """Clears both refresh_token and session_hint cookies."""
    response.delete_cookie(
        key="refresh_token",
        path="/api/v1/auth",
    )
    response.delete_cookie(
        key="session_hint",
        path="/",
    )
