"""
RBAC demonstration and testing router.
Enabled strictly when ENVIRONMENT != 'production'.
Exposes endpoints for testing each role, permission, and ownership scoping.
"""

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    require_permissions,
    require_roles,
    scope_to_owner,
)
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.user import User, UserRole

router = APIRouter(prefix="/_rbac-demo", tags=["RBAC Demo (Dev Only)"])


@router.get("/admin-only")
def demo_admin_only(
    user: User = Depends(require_roles(UserRole.ADMIN)),
) -> dict[str, Any]:
    return {"message": "Admin access granted", "user_id": str(user.id), "role": user.role.value}


@router.get("/staff-only")
def demo_staff_only(
    user: User = Depends(require_roles(UserRole.STAFF)),
) -> dict[str, Any]:
    return {"message": "Staff access granted", "user_id": str(user.id), "role": user.role.value}


@router.get("/customer-only")
def demo_customer_only(
    user: User = Depends(require_roles(UserRole.CUSTOMER)),
) -> dict[str, Any]:
    return {"message": "Customer access granted", "user_id": str(user.id), "role": user.role.value}


@router.get("/any-authenticated")
def demo_any_authenticated(
    user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return {
        "message": "Authenticated access granted",
        "user_id": str(user.id),
        "role": user.role.value,
    }


@router.get("/perm/user-manage")
def demo_perm_user_manage(
    user: User = Depends(require_permissions(Permission.USER_MANAGE)),
) -> dict[str, Any]:
    return {"message": "Granted permission user:manage", "user_id": str(user.id)}


@router.get("/perm/product-read")
def demo_perm_product_read(
    user: User = Depends(require_permissions(Permission.PRODUCT_READ)),
) -> dict[str, Any]:
    return {"message": "Granted permission product:read", "user_id": str(user.id)}


@router.get("/perm/product-write")
def demo_perm_product_write(
    user: User = Depends(require_permissions(Permission.PRODUCT_WRITE)),
) -> dict[str, Any]:
    return {"message": "Granted permission product:write", "user_id": str(user.id)}


@router.get("/perm/subscription-confirm")
def demo_perm_subscription_confirm(
    user: User = Depends(require_permissions(Permission.SUBSCRIPTION_CONFIRM)),
) -> dict[str, Any]:
    return {"message": "Granted permission subscription:confirm", "user_id": str(user.id)}


@router.get("/perm/portal-own")
def demo_perm_portal_own(
    user: User = Depends(require_permissions(Permission.PORTAL_OWN)),
) -> dict[str, Any]:
    return {"message": "Granted permission portal:own", "user_id": str(user.id)}


@router.get("/perm/customer-read")
def demo_perm_customer_read(
    user: User = Depends(require_permissions(Permission.CUSTOMER_READ)),
) -> dict[str, Any]:
    return {"message": "Granted permission customer:read", "user_id": str(user.id)}


@router.get("/perm/customer-write")
def demo_perm_customer_write(
    user: User = Depends(require_permissions(Permission.CUSTOMER_WRITE)),
) -> dict[str, Any]:
    return {"message": "Granted permission customer:write", "user_id": str(user.id)}


@router.get("/perm/payment-term-read")
def demo_perm_payment_term_read(
    user: User = Depends(require_permissions(Permission.PAYMENT_TERM_READ)),
) -> dict[str, Any]:
    return {"message": "Granted permission payment_term:read", "user_id": str(user.id)}


@router.get("/perm/payment-term-write")
def demo_perm_payment_term_write(
    user: User = Depends(require_permissions(Permission.PAYMENT_TERM_WRITE)),
) -> dict[str, Any]:
    return {"message": "Granted permission payment_term:write", "user_id": str(user.id)}


@router.get("/perm/subscription-close")
def demo_perm_subscription_close(
    user: User = Depends(require_permissions(Permission.SUBSCRIPTION_CLOSE)),
) -> dict[str, Any]:
    return {"message": "Granted permission subscription:close", "user_id": str(user.id)}


@router.get("/scoped-data")
def demo_scoped_data(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """
    Demonstrates scope_to_owner pattern.
    Queries the User table scoping by User.id.
    - Customer only sees their own user record.
    - Admin / Staff sees all records.
    """
    stmt = select(User.id, User.email, User.role)
    stmt = scope_to_owner(stmt, user, User.id)
    results = db.execute(stmt).all()

    return {
        "viewer_role": user.role.value,
        "count": len(results),
        "records": [{"id": str(r.id), "email": r.email, "role": r.role.value} for r in results],
    }
