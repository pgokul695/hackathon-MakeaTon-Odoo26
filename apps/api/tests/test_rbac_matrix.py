"""
Parameterized RBAC matrix tests verifying role and permission enforcement
across all user roles against the _rbac-demo router.
"""

import pytest
from fastapi.testclient import TestClient

from app.models.user import UserRole

# Matrix of (endpoint, role, expected_status)
RBAC_MATRIX = [
    # admin-only endpoint
    ("/api/v1/_rbac-demo/admin-only", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/admin-only", UserRole.STAFF, 403),
    ("/api/v1/_rbac-demo/admin-only", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/admin-only", None, 401),
    # staff-only endpoint
    ("/api/v1/_rbac-demo/staff-only", UserRole.STAFF, 200),
    ("/api/v1/_rbac-demo/staff-only", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/staff-only", None, 401),
    # customer-only endpoint
    ("/api/v1/_rbac-demo/customer-only", UserRole.CUSTOMER, 200),
    ("/api/v1/_rbac-demo/customer-only", UserRole.STAFF, 403),
    ("/api/v1/_rbac-demo/customer-only", None, 401),
    # Permission: user:manage (Admin only)
    ("/api/v1/_rbac-demo/perm/user-manage", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/user-manage", UserRole.STAFF, 403),
    ("/api/v1/_rbac-demo/perm/user-manage", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/user-manage", None, 401),
    # Permission: product:read (Admin and Staff)
    ("/api/v1/_rbac-demo/perm/product-read", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/product-read", UserRole.STAFF, 200),
    ("/api/v1/_rbac-demo/perm/product-read", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/product-read", None, 401),
    # Permission: product:write (Admin only, NOT staff)
    ("/api/v1/_rbac-demo/perm/product-write", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/product-write", UserRole.STAFF, 403),
    ("/api/v1/_rbac-demo/perm/product-write", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/product-write", None, 401),
    # Permission: subscription:confirm (Admin and Staff)
    ("/api/v1/_rbac-demo/perm/subscription-confirm", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/subscription-confirm", UserRole.STAFF, 200),
    ("/api/v1/_rbac-demo/perm/subscription-confirm", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/subscription-confirm", None, 401),
    # Permission: portal:own (Admin and Customer)
    ("/api/v1/_rbac-demo/perm/portal-own", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/portal-own", UserRole.STAFF, 403),
    ("/api/v1/_rbac-demo/perm/portal-own", UserRole.CUSTOMER, 200),
    ("/api/v1/_rbac-demo/perm/portal-own", None, 401),
    # Permission: customer:read (Admin and Staff)
    ("/api/v1/_rbac-demo/perm/customer-read", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/customer-read", UserRole.STAFF, 200),
    ("/api/v1/_rbac-demo/perm/customer-read", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/customer-read", None, 401),
    # Permission: customer:write (Admin and Staff)
    ("/api/v1/_rbac-demo/perm/customer-write", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/customer-write", UserRole.STAFF, 200),
    ("/api/v1/_rbac-demo/perm/customer-write", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/customer-write", None, 401),
    # Permission: payment_term:read (Admin and Staff)
    ("/api/v1/_rbac-demo/perm/payment-term-read", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/payment-term-read", UserRole.STAFF, 200),
    ("/api/v1/_rbac-demo/perm/payment-term-read", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/payment-term-read", None, 401),
    # Permission: payment_term:write (Admin only, staff read-only)
    ("/api/v1/_rbac-demo/perm/payment-term-write", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/payment-term-write", UserRole.STAFF, 403),
    ("/api/v1/_rbac-demo/perm/payment-term-write", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/payment-term-write", None, 401),
    # Permission: subscription:close (Admin and Staff)
    ("/api/v1/_rbac-demo/perm/subscription-close", UserRole.ADMIN, 200),
    ("/api/v1/_rbac-demo/perm/subscription-close", UserRole.STAFF, 200),
    ("/api/v1/_rbac-demo/perm/subscription-close", UserRole.CUSTOMER, 403),
    ("/api/v1/_rbac-demo/perm/subscription-close", None, 401),
]


@pytest.mark.parametrize("endpoint,role,expected_status", RBAC_MATRIX)
def test_rbac_matrix_endpoint_access(
    client: TestClient,
    make_user,
    auth_headers,
    endpoint: str,
    role: UserRole | None,
    expected_status: int,
):
    headers = {}
    if role is not None:
        user = make_user(email=f"user_{role.value}@brightloop.software", role=role)
        headers = auth_headers(user)

    response = client.get(endpoint, headers=headers)
    assert response.status_code == expected_status
    if expected_status in (401, 403):
        assert "error" in response.json()
        assert response.json()["error"]["code"] in ("AUTHENTICATION_FAILED", "FORBIDDEN")


def test_customer_ownership_scoping(client: TestClient, make_user, auth_headers):
    cust1 = make_user(email="c1@brightloop.software", role=UserRole.CUSTOMER)
    make_user(email="c2@brightloop.software", role=UserRole.CUSTOMER)
    staff = make_user(email="s1@brightloop.software", role=UserRole.STAFF)

    # Customer 1 queries scoped data -> only sees cust1 row
    res_c1 = client.get("/api/v1/_rbac-demo/scoped-data", headers=auth_headers(cust1))
    assert res_c1.status_code == 200
    data_c1 = res_c1.json()
    assert data_c1["count"] == 1
    assert data_c1["records"][0]["email"] == "c1@brightloop.software"

    # Staff queries scoped data -> sees all records
    res_staff = client.get("/api/v1/_rbac-demo/scoped-data", headers=auth_headers(staff))
    assert res_staff.status_code == 200
    data_staff = res_staff.json()
    assert data_staff["count"] >= 3
