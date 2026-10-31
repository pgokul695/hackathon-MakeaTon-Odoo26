"""
Authentication integration tests:
- Customer registration and profile creation
- Duplicate email case-insensitivity
- Generic login error parity and 5-failure lockout
- Refresh token rotation and reuse detection
- Logout and logout-all
"""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.email import EmailOutbox
from app.models.user import User, UserRole


def test_registration_creates_customer_only(client: TestClient, db_session: Session):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "NewCustomer@Example.com",
            "password": "StrongPassword!2026",
            "full_name": "Alice Wonderland",
            "company_name": "Wonderland Corp",
            "phone": "+1-555-0100",
        },
    )
    assert response.status_code == 201
    data = response.json()

    assert data["user"]["role"] == "customer"
    assert data["user"]["email"] == "newcustomer@example.com"  # Stored lowercased
    assert data["access_token"]
    assert "refresh_token" in response.cookies
    assert "session_hint" in response.cookies
    assert response.cookies["session_hint"] == "1:customer"

    # Verify customer profile created in DB
    user = db_session.execute(
        select(User).where(User.email == "newcustomer@example.com")
    ).scalar_one()
    assert user.role == UserRole.CUSTOMER
    assert user.customer_profile is not None
    assert user.customer_profile.company_name == "Wonderland Corp"

    # Verify welcome and verification emails enqueued in outbox
    emails = (
        db_session.execute(
            select(EmailOutbox).where(EmailOutbox.to_email == "newcustomer@example.com")
        )
        .scalars()
        .all()
    )
    templates = {e.template for e in emails}
    assert "verify_email" in templates
    assert "welcome" in templates


def test_registration_weak_password_rejected_with_unmet_rules(client: TestClient):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.com",
            "password": "short",
            "full_name": "Shorty",
        },
    )
    assert response.status_code == 422
    err = response.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    # Must list all unmet rules
    assert isinstance(err["details"], list)
    assert any("at least 9 characters" in r for r in err["details"])


def test_registration_duplicate_email_case_insensitive(client: TestClient, make_user):
    make_user(email="alice@brightloop.software", role=UserRole.CUSTOMER)

    # Try registering with different casing
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ALICE@brightloop.software",
            "password": "ValidPassword!2026",
            "full_name": "Alice Duplicate",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


def test_login_generic_error_parity(client: TestClient, make_user):
    make_user(email="registered@brightloop.software", password="ValidPassword!2026")

    # 1. Non-existent email
    res1 = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@brightloop.software", "password": "ValidPassword!2026"},
    )
    # 2. Existing email with wrong password
    res2 = client.post(
        "/api/v1/auth/login",
        json={"email": "registered@brightloop.software", "password": "WrongPassword!2026"},
    )

    assert res1.status_code == 401
    assert res2.status_code == 401
    # Both must return identical generic message
    assert res1.json()["error"]["message"] == res2.json()["error"]["message"]
    assert res1.json()["error"]["code"] == res2.json()["error"]["code"]


def test_login_lockout_after_5_failures(client: TestClient, make_user):
    make_user(email="lockme@brightloop.software", password="CorrectPassword!2026")

    # Attempt 1 to 4: generic invalid credentials
    for _i in range(4):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "lockme@brightloop.software", "password": "BadPassword!1"},
        )
        assert res.status_code == 401
        assert res.json()["error"]["code"] == "AUTHENTICATION_FAILED"

    # Attempt 5: triggers lockout
    res5 = client.post(
        "/api/v1/auth/login",
        json={"email": "lockme@brightloop.software", "password": "BadPassword!1"},
    )
    assert res5.status_code == 401
    assert res5.json()["error"]["code"] == "ACCOUNT_LOCKED"
    assert "try again later" in res5.json()["error"]["message"].lower()

    # Even with correct password, login is blocked while locked
    res_correct = client.post(
        "/api/v1/auth/login",
        json={"email": "lockme@brightloop.software", "password": "CorrectPassword!2026"},
    )
    assert res_correct.status_code == 401
    assert res_correct.json()["error"]["code"] == "ACCOUNT_LOCKED"


def test_refresh_token_rotation_and_reuse_detection(client: TestClient, make_user):
    make_user(email="session@brightloop.software", password="ValidPassword!2026")

    # 1. Log in to get refresh cookie
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "session@brightloop.software", "password": "ValidPassword!2026"},
    )
    assert login_res.status_code == 200
    token1 = login_res.cookies.get("refresh_token")
    assert token1 is not None

    # 2. First refresh (valid rotation)
    refresh1_res = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000"},
        cookies={"refresh_token": token1},
    )
    assert refresh1_res.status_code == 200
    token2 = refresh1_res.cookies.get("refresh_token")
    assert token2 is not None
    assert token2 != token1

    # 3. Present rotated token1 again -> REUSE DETECTED!
    reuse_res = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000"},
        cookies={"refresh_token": token1},
    )
    assert reuse_res.status_code == 401

    # 4. Token2 (which was in the same family) should now also be revoked!
    token2_res = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000"},
        cookies={"refresh_token": token2},
    )
    assert token2_res.status_code == 401


def test_logout_and_logout_all(client: TestClient, make_user, auth_headers):
    user = make_user(email="logout@brightloop.software", password="ValidPassword!2026")

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "logout@brightloop.software", "password": "ValidPassword!2026"},
    )
    assert login_res.status_code == 200
    refresh_token = login_res.cookies.get("refresh_token")

    # Logout
    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "http://localhost:3000"},
        cookies={"refresh_token": refresh_token},
    )
    assert logout_res.status_code == 200

    # Refresh with logged-out token fails
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000"},
        cookies={"refresh_token": refresh_token},
    )
    assert refresh_res.status_code == 401

    # Logout all
    headers = auth_headers(user)
    logout_all_res = client.post(
        "/api/v1/auth/logout-all",
        headers={**headers, "Origin": "http://localhost:3000"},
    )
    assert logout_all_res.status_code == 200
