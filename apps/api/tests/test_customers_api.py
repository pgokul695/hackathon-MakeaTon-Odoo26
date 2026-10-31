
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.email import EmailOutbox
from app.models.user import UserRole
from app.repositories import user_repo


def test_customer_crud_and_archival(client: TestClient, make_user, auth_headers):
    admin = make_user(email="admin_cust@brightloop.software", role=UserRole.ADMIN)
    headers = auth_headers(admin)

    # 1. Create customer without login
    create_payload = {
        "name": "Wayne Enterprises Contact",
        "company_name": "Wayne Enterprises",
        "email": "procurement@wayne.com",
        "phone": "+1-555-9999",
        "tax_id": "36AAACW1111D1Z1",
        "notes": "Key enterprise account",
        "billing_address": {"city": "Gotham", "country": "USA"},
    }
    res = client.post("/api/v1/customers", json=create_payload, headers=headers)
    assert res.status_code == 201
    cust_data = res.json()
    assert cust_data["name"] == create_payload["name"]
    assert cust_data["email"] == "procurement@wayne.com"
    assert cust_data["is_active"] is True
    assert cust_data["has_portal_login"] is False
    customer_id = cust_data["id"]

    # 2. Get customer
    res = client.get(f"/api/v1/customers/{customer_id}", headers=headers)
    assert res.status_code == 200
    assert res.json()["id"] == customer_id

    # 3. List customers with search and filters
    res = client.get("/api/v1/customers?q=Wayne", headers=headers)
    assert res.status_code == 200
    assert len(res.json()["items"]) == 1

    res = client.get("/api/v1/customers?has_portal_login=true", headers=headers)
    assert res.status_code == 200
    assert all(item["has_portal_login"] is True for item in res.json()["items"])

    # 4. Patch customer
    patch_res = client.patch(
        f"/api/v1/customers/{customer_id}",
        json={"phone": "+1-555-8888", "notes": "Updated notes"},
        headers=headers,
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["phone"] == "+1-555-8888"
    assert patch_res.json()["notes"] == "Updated notes"

    # 5. Archive customer
    arch_res = client.delete(f"/api/v1/customers/{customer_id}", headers=headers)
    assert arch_res.status_code == 200
    assert arch_res.json()["is_active"] is False

    # 6. Restore customer
    rest_res = client.post(f"/api/v1/customers/{customer_id}/restore", headers=headers)
    assert rest_res.status_code == 200
    assert rest_res.json()["is_active"] is True


def test_customer_duplicate_active_email_rejected(client: TestClient, make_user, auth_headers):
    staff = make_user(email="staff_cust@brightloop.software", role=UserRole.STAFF)
    headers = auth_headers(staff)

    payload = {"name": "Test Dupe", "email": "dupe@example.com"}
    res1 = client.post("/api/v1/customers", json=payload, headers=headers)
    assert res1.status_code == 201

    # Attempt to create duplicate active customer with same email (case-insensitive)
    payload_dupe = {"name": "Test Dupe 2", "email": "DUPE@example.com"}
    res2 = client.post("/api/v1/customers", json=payload_dupe, headers=headers)
    assert res2.status_code == 409
    assert "already exists" in res2.json()["error"]["message"]


def test_customer_portal_linking_via_invitation(
    client: TestClient, make_user, auth_headers, db_session: Session
):
    admin = make_user(email="admin_inv@brightloop.software", role=UserRole.ADMIN)
    headers = auth_headers(admin)

    # 1. Create unlinked customer
    cust_res = client.post(
        "/api/v1/customers",
        json={"name": "Alice Corp", "email": "alice_portal@example.com"},
        headers=headers,
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.json()["id"]

    # 2. Staff sends portal invitation
    inv_res = client.post(f"/api/v1/customers/{cust_id}/portal-invitation", headers=headers)
    assert inv_res.status_code == 201
    inv_data = inv_res.json()
    assert inv_data["email"] == "alice_portal@example.com"
    assert inv_data["role"] == "customer"
    assert inv_data["status"] == "pending"

    # Fetch raw token from outbox
    from app.models.email import EmailOutbox

    outbox_email = (
        db_session.execute(
            select(EmailOutbox).where(
                EmailOutbox.to_email == "alice_portal@example.com",
                EmailOutbox.template == "portal_invite",
            )
        )
        .scalars()
        .first()
    )
    assert outbox_email is not None
    token = outbox_email.payload["token"]

    # 3. Accept invitation
    accept_res = client.post(
        "/api/v1/auth/accept-invite",
        json={
            "token": token,
            "password": "Password123!",
            "full_name": "Alice In Portal",
        },
    )
    assert accept_res.status_code == 201

    # 4. Verify customer is now linked to the newly created user
    cust_updated = client.get(f"/api/v1/customers/{cust_id}", headers=headers).json()
    assert cust_updated["has_portal_login"] is True
    assert cust_updated["user_id"] is not None


def test_customer_portal_linking_via_verified_email_match(
    client: TestClient, make_user, auth_headers, db_session: Session
):
    admin = make_user(email="admin_link@brightloop.software", role=UserRole.ADMIN)
    headers = auth_headers(admin)

    # 1. Staff creates unlinked customer
    unlinked_email = "selfreg_cust@example.com"
    cust_res = client.post(
        "/api/v1/customers",
        json={"name": "Self Register Target", "email": unlinked_email},
        headers=headers,
    )
    assert cust_res.status_code == 201
    cust_id = cust_res.json()["id"]

    # 2. User self-registers with the same email
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": unlinked_email,
            "password": "Password123!",
            "full_name": "Self Registered User",
        },
    )
    assert reg_res.status_code == 201

    # 3. Prior to email verification, account is NOT linked to pre-existing customer
    check_cust = client.get(f"/api/v1/customers/{cust_id}", headers=headers).json()
    assert check_cust["has_portal_login"] is False

    # Fetch user & raw verification token from the enqueued email outbox
    new_user = user_repo.get_by_email(db_session, unlinked_email)
    assert new_user is not None
    outbox_item = (
        db_session.execute(
            select(EmailOutbox).where(
                EmailOutbox.to_email == unlinked_email,
                EmailOutbox.template == "verify_email",
            )
        )
        .scalars()
        .first()
    )
    assert outbox_item is not None
    raw_token = outbox_item.payload["token"]

    # 4. User verifies email
    verify_res = client.post(
        "/api/v1/auth/verify-email",
        json={"token": raw_token},
    )
    assert verify_res.status_code == 200

    # 5. After verification, customer is linked!
    check_cust_after = client.get(f"/api/v1/customers/{cust_id}", headers=headers).json()
    assert check_cust_after["has_portal_login"] is True
    assert check_cust_after["user_id"] == str(new_user.id)
