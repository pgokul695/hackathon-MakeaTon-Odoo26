"""
Role-Based Access Control (RBAC) Permissions Framework.

Defines all application-level permissions and mapping of UserRole to permitted actions.
Used across API routers and service methods to enforce least-privilege access.
"""

from enum import StrEnum

from app.models.user import UserRole


class Permission(StrEnum):
    # User / Admin Management
    USER_MANAGE = "user:manage"

    # Customer Management
    CUSTOMER_READ = "customer:read"
    CUSTOMER_WRITE = "customer:write"

    # Payment Terms
    PAYMENT_TERM_READ = "payment_term:read"
    PAYMENT_TERM_WRITE = "payment_term:write"

    # Catalog & Configuration
    PRODUCT_READ = "product:read"
    PRODUCT_WRITE = "product:write"
    PLAN_READ = "plan:read"
    PLAN_WRITE = "plan:write"
    TAX_READ = "tax:read"
    TAX_WRITE = "tax:write"
    DISCOUNT_READ = "discount:read"
    DISCOUNT_WRITE = "discount:write"
    TEMPLATE_READ = "template:read"
    TEMPLATE_WRITE = "template:write"

    # Subscriptions
    SUBSCRIPTION_READ = "subscription:read"
    SUBSCRIPTION_WRITE = "subscription:write"
    SUBSCRIPTION_CONFIRM = "subscription:confirm"
    SUBSCRIPTION_CLOSE = "subscription:close"

    # Invoices
    INVOICE_READ = "invoice:read"
    INVOICE_WRITE = "invoice:write"
    INVOICE_CONFIRM = "invoice:confirm"
    INVOICE_CANCEL = "invoice:cancel"
    INVOICE_SEND = "invoice:send"

    # Payments & Finance
    PAYMENT_READ = "payment:read"
    PAYMENT_RECORD = "payment:record"
    PAYMENT_VOID = "payment:void"
    REPORT_READ = "report:read"

    # Customer Portal
    PORTAL_OWN = "portal:own"


ALL_PERMISSIONS: set[str] = {p.value for p in Permission}

READ_PERMISSIONS: set[str] = {
    Permission.CUSTOMER_READ.value,
    Permission.PAYMENT_TERM_READ.value,
    Permission.PRODUCT_READ.value,
    Permission.PLAN_READ.value,
    Permission.TAX_READ.value,
    Permission.DISCOUNT_READ.value,
    Permission.TEMPLATE_READ.value,
    Permission.SUBSCRIPTION_READ.value,
    Permission.INVOICE_READ.value,
    Permission.PAYMENT_READ.value,
    Permission.REPORT_READ.value,
}

STAFF_PERMISSIONS: set[str] = READ_PERMISSIONS | {
    Permission.CUSTOMER_WRITE.value,
    Permission.SUBSCRIPTION_WRITE.value,
    Permission.SUBSCRIPTION_CONFIRM.value,
    Permission.SUBSCRIPTION_CLOSE.value,
    Permission.INVOICE_WRITE.value,
    Permission.INVOICE_CONFIRM.value,
    Permission.INVOICE_CANCEL.value,
    Permission.INVOICE_SEND.value,
    Permission.PAYMENT_RECORD.value,
}

CUSTOMER_PERMISSIONS: set[str] = {
    Permission.PORTAL_OWN.value,
}

ROLE_PERMISSIONS: dict[UserRole, set[str]] = {
    UserRole.ADMIN: ALL_PERMISSIONS,
    UserRole.STAFF: STAFF_PERMISSIONS,
    UserRole.CUSTOMER: CUSTOMER_PERMISSIONS,
}


def role_has_permission(role: UserRole | str, permission: str | Permission) -> bool:
    """Check if a given role has a specific permission."""
    if isinstance(role, str):
        try:
            role = UserRole(role)
        except ValueError:
            return False
    perm_val = permission.value if isinstance(permission, Permission) else permission
    return perm_val in ROLE_PERMISSIONS.get(role, set())
