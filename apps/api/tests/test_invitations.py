"""
Staff invitation lifecycle integration tests:
- Admin permission enforcement (admin only; staff/customer 403, anon 401)
- Invitation creation, resend, and revocation
- Duplicate email conflict checks
- Invitation validation and acceptance into staff role
"""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.email import EmailOutbox
from app.models.user import User, UserRole


def test_only_admin_can_invite(client: TestClient, make_user, auth_headers):
    admin = make_user(email="admin@brightloop.software", role=UserRole.ADMIN)
    staff = make_user(email="staff@brightloop.software", role=UserRole.STAFF)
    customer = make_user(email="customer@brightloop.software", role=UserRole.CUSTOMER)

    invite_payload = {"email": "newbie@brightloop.software", "full_name": "Newbie"}

    # 1. Anonymous -> 401
    res_anon = client.post("/api/v1/admin/staff/invitations", json=invite_payload)
    assert res_anon.status_code == 401

    # 2. Customer -> 403
    res_cust = client.post(
        "/api/v1/admin/staff/invitations",
        json=invite_payload,
        headers=auth_headers(customer),
    )
    assert res_cust.status_code == 403

    # 3. Staff -> 403
    res_staff = client.post(
        "/api/v1/admin/staff/invitations",
        json=invite_payload,
        headers=auth_headers(staff),
    )
    assert res_staff.status_code == 403

    # 4. Admin -> 201 Created
    res_admin = client.post(
        "/api/v1/admin/staff/invitations",
        json=invite_payload,
        headers=auth_headers(admin),
    )
    assert res_admin.status_code == 201


def test_invitation_lifecycle_and_acceptance(
    client: TestClient, make_user, auth_headers, db_session: Session
):
    admin = make_user(email="chief@brightloop.software", role=UserRole.ADMIN)

    # 1. Create invitation
    invite_res = client.post(
        "/api/v1/admin/staff/invitations",
        json={"email": "operator@brightloop.software", "full_name": "Bob Operator"},
        headers=auth_headers(admin),
    )
    assert invite_res.status_code == 201
    invite_res.json()["id"]

    # Check outbox email
    outbox_email = db_session.execute(
        select(EmailOutbox).where(EmailOutbox.to_email == "operator@brightloop.software")
    ).scalar_one()
    token = outbox_email.payload["token"]

    # 2. Inspect invitation publicly via token
    inspect_res = client.get(f"/api/v1/auth/invite/{token}")
    assert inspect_res.status_code == 200
    inspect_data = inspect_res.json()
    assert "@brightloop.software" in inspect_data["email"]
    assert "***" in inspect_data["email"]
    assert inspect_data["role"] == "staff"

    # 3. Accept invitation
    accept_res = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": token,
            "full_name": "Bob Operator",
            "password": "StrongStaffPassword!2026",
        },
    )
    assert accept_res.status_code == 201
    assert accept_res.json()["user"]["role"] == "staff"
    assert "refresh_token" in accept_res.cookies

    # 4. Verify user in database is staff
    staff_user = db_session.execute(
        select(User).where(User.email == "operator@brightloop.software")
    ).scalar_one()
    assert staff_user.role == UserRole.STAFF
    assert staff_user.is_active is True

    # 5. Accepting again fails
    reuse_accept = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": token,
            "full_name": "Bob Operator",
            "password": "StrongStaffPassword!2026",
        },
    )
    assert reuse_accept.status_code == 401


def test_invite_duplicate_email_conflict(client: TestClient, make_user, auth_headers):
    admin = make_user(email="boss@brightloop.software", role=UserRole.ADMIN)
    make_user(email="existing@brightloop.software", role=UserRole.CUSTOMER)

    res = client.post(
        "/api/v1/admin/staff/invitations",
        json={"email": "EXISTING@brightloop.software"},
        headers=auth_headers(admin),
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CONFLICT"


def test_resend_and_revoke_invitation(client: TestClient, make_user, auth_headers):
    admin = make_user(email="admin2@brightloop.software", role=UserRole.ADMIN)

    # Create invite
    res = client.post(
        "/api/v1/admin/staff/invitations",
        json={"email": "temp@brightloop.software"},
        headers=auth_headers(admin),
    )
    invite_id = res.json()["id"]

    # Resend invite
    resend_res = client.post(
        f"/api/v1/admin/staff/invitations/{invite_id}/resend",
        headers=auth_headers(admin),
    )
    assert resend_res.status_code == 200

    # Revoke invite
    revoke_res = client.delete(
        f"/api/v1/admin/staff/invitations/{invite_id}",
        headers=auth_headers(admin),
    )
    assert revoke_res.status_code == 200
    assert revoke_res.json()["revoked_at"] is not None
