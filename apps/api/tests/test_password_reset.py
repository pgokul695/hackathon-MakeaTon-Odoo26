"""
Password reset flow integration tests:
- No user enumeration (identical 202 response for existing and nonexistent emails)
- Single-use token enforcement
- Session revocation on password reset
- Email notification trigger
"""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.email import EmailOutbox


def test_forgot_password_no_user_enumeration(client: TestClient, make_user):
    make_user(email="realuser@brightloop.software")

    # Real user
    res_real = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "realuser@brightloop.software"},
    )
    # Fake user
    res_fake = client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "fakeuser@brightloop.software"},
    )

    assert res_real.status_code == 202
    assert res_fake.status_code == 202
    assert res_real.json() == res_fake.json()


def test_password_reset_flow_and_session_revocation(
    client: TestClient, make_user, db_session: Session
):
    make_user(email="resetme@brightloop.software", password="OldPassword!2026")

    # 1. User has an active login session
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@brightloop.software", "password": "OldPassword!2026"},
    )
    assert login_res.status_code == 200
    old_refresh = login_res.cookies.get("refresh_token")

    # 2. Request forgot password
    client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "resetme@brightloop.software"},
    )

    # Find the password reset email in outbox
    reset_email = db_session.execute(
        select(EmailOutbox).where(
            EmailOutbox.to_email == "resetme@brightloop.software",
            EmailOutbox.template == "password_reset",
        )
    ).scalar_one()

    token = reset_email.payload["token"]

    # 3. Complete password reset with weak password -> rejected
    weak_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "weak"},
    )
    assert weak_res.status_code == 422

    # 4. Complete reset with valid password
    valid_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "NewStrongPassword!2026"},
    )
    assert valid_res.status_code == 200

    # 5. Token is single-use -> second reset with same token fails
    reuse_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "AnotherPassword!2026"},
    )
    assert reuse_res.status_code == 401

    # 6. Old session is dead -> old refresh token fails
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000"},
        cookies={"refresh_token": old_refresh},
    )
    assert refresh_res.status_code == 401

    # 7. Old password fails
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@brightloop.software", "password": "OldPassword!2026"},
    )
    assert old_login.status_code == 401

    # 8. New password succeeds
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@brightloop.software", "password": "NewStrongPassword!2026"},
    )
    assert new_login.status_code == 200

    # 9. Password changed notice email enqueued
    changed_email = db_session.execute(
        select(EmailOutbox).where(
            EmailOutbox.to_email == "resetme@brightloop.software",
            EmailOutbox.template == "password_changed",
        )
    ).scalar_one()
    assert changed_email is not None
