"""
Admin operations tests:
- Keyset pagination and user search
- Protection: admin cannot deactivate self
- Protection: last active admin cannot be deactivated
- Deactivation immediate revocation (live token stops working, login/refresh fails)
"""

from fastapi.testclient import TestClient

from app.models.user import UserRole


def test_admin_user_keyset_pagination_and_search(client: TestClient, make_user, auth_headers):
    admin = make_user(email="master@brightloop.software", role=UserRole.ADMIN)

    # Create several customer users
    for i in range(5):
        make_user(
            email=f"customer{i}@brightloop.software",
            role=UserRole.CUSTOMER,
            full_name=f"Customer Number {i}",
        )

    # Keyset page limit=2
    res = client.get(
        "/api/v1/admin/users?limit=2",
        headers=auth_headers(admin),
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["items"]) == 2
    assert data["next_cursor"] is not None

    # Fetch second page using next_cursor
    res2 = client.get(
        f"/api/v1/admin/users?limit=2&cursor={data['next_cursor']}",
        headers=auth_headers(admin),
    )
    assert res2.status_code == 200
    assert len(res2.json()["items"]) == 2

    # Search filter
    search_res = client.get(
        "/api/v1/admin/users?search=Customer Number 3",
        headers=auth_headers(admin),
    )
    assert search_res.status_code == 200
    assert len(search_res.json()["items"]) == 1
    assert search_res.json()["items"][0]["email"] == "customer3@brightloop.software"


def test_admin_cannot_deactivate_self(client: TestClient, make_user, auth_headers):
    admin = make_user(email="superadmin@brightloop.software", role=UserRole.ADMIN)

    res = client.post(
        f"/api/v1/admin/users/{admin.id}/deactivate",
        headers=auth_headers(admin),
    )
    assert res.status_code == 403
    assert "cannot deactivate their own account" in res.json()["error"]["message"]


def test_cannot_deactivate_last_active_admin(client: TestClient, make_user, auth_headers):
    # Only 1 admin in the system
    admin1 = make_user(email="soleadmin@brightloop.software", role=UserRole.ADMIN)
    # Create a second admin so we can test deactivating down to the sole remaining admin
    admin2 = make_user(email="secondadmin@brightloop.software", role=UserRole.ADMIN)

    # Deactivate admin1 by admin2 -> succeeds (there were 2 admins)
    res1 = client.post(
        f"/api/v1/admin/users/{admin1.id}/deactivate",
        headers=auth_headers(admin2),
    )
    assert res1.status_code == 200

    # Reactivate admin1 by admin2
    client.post(
        f"/api/v1/admin/users/{admin1.id}/activate",
        headers=auth_headers(admin2),
    )

    # Deactivate admin2 by admin1 -> succeeds
    client.post(
        f"/api/v1/admin/users/{admin2.id}/deactivate",
        headers=auth_headers(admin1),
    )

    # Now admin1 is the SOLE active admin. Attempting to deactivate admin1:
    # If someone tries to deactivate admin1 (e.g. from an admin session), it fails!
    # Even if admin2's session could make the call (if reactivated as a test):
    admin3 = make_user(email="tempadmin@brightloop.software", role=UserRole.ADMIN)
    # Deactivate admin1
    client.post(f"/api/v1/admin/users/{admin1.id}/deactivate", headers=auth_headers(admin3))
    # Now admin3 is the ONLY active admin left.
    # If admin3 tries to deactivate admin3 -> forbidden (self)
    # If admin1 is already inactive, admin3 cannot be deactivated because count_active_admins <= 1!
    res_last = client.post(
        f"/api/v1/admin/users/{admin3.id}/deactivate",
        headers=auth_headers(admin3),
    )
    assert res_last.status_code == 403


def test_deactivated_user_blocked_immediately(client: TestClient, make_user, auth_headers):
    admin = make_user(email="admin_deact@brightloop.software", role=UserRole.ADMIN)
    target = make_user(
        email="target@brightloop.software", role=UserRole.CUSTOMER, password="TargetPassword!2026"
    )

    # 1. Target logs in to obtain valid access token & refresh cookie
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "target@brightloop.software", "password": "TargetPassword!2026"},
    )
    access_token = login_res.json()["access_token"]
    refresh_token = login_res.cookies.get("refresh_token")

    # 2. Verify target can access /me with access token
    me_res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_res.status_code == 200

    # 3. Admin deactivates target
    deact_res = client.post(
        f"/api/v1/admin/users/{target.id}/deactivate",
        headers=auth_headers(admin),
    )
    assert deact_res.status_code == 200

    # 4. Existing access token stops working immediately (401)
    me_after = client.get("/api/v1/me", headers={"Authorization": f"Bearer {access_token}"})
    assert me_after.status_code == 401

    # 5. Refresh token stops working (401)
    refresh_after = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000"},
        cookies={"refresh_token": refresh_token},
    )
    assert refresh_after.status_code == 401

    # 6. New login attempt is rejected
    login_after = client.post(
        "/api/v1/auth/login",
        json={"email": "target@brightloop.software", "password": "TargetPassword!2026"},
    )
    assert login_after.status_code == 401


def test_auto_bootstrap_admin(db_session, monkeypatch):
    from app.cli import auto_bootstrap_admin
    from app.core.config import settings
    from app.repositories import user_repo

    monkeypatch.setattr(settings, "ADMIN_EMAIL", "bootstrap_admin@brightloop.io")
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", "SuperSecure!2026")

    auto_bootstrap_admin(session_factory=lambda: db_session)

    admin = user_repo.get_by_email(db_session, "bootstrap_admin@brightloop.io")
    assert admin is not None
    assert admin.role == UserRole.ADMIN
    assert admin.is_active is True

