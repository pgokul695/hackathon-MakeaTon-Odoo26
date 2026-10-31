from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import UserRole


@pytest.fixture
def admin_user(make_user):
    return make_user(email="admin.cat@brightloop.software", role=UserRole.ADMIN)


@pytest.fixture
def staff_user(make_user):
    return make_user(email="staff.cat@brightloop.software", role=UserRole.STAFF)


@pytest.fixture
def customer_user(make_user):
    return make_user(email="customer.cat@brightloop.software", role=UserRole.CUSTOMER)


# ------------------------------------------------------------------------------
# 1. RBAC Matrix Tests
# ------------------------------------------------------------------------------


def test_rbac_catalog_endpoints(
    client: TestClient, admin_user, staff_user, customer_user, auth_headers
):
    admin_hdr = auth_headers(admin_user)
    staff_hdr = auth_headers(staff_user)
    cust_hdr = auth_headers(customer_user)

    # 1. Products: Admin can create, Staff can read but not write, Cust 403, Anon 401
    anon_resp = client.get("/api/v1/products")
    assert anon_resp.status_code == 401

    cust_resp = client.get("/api/v1/products", headers=cust_hdr)
    assert cust_resp.status_code == 403

    staff_resp = client.get("/api/v1/products", headers=staff_hdr)
    assert staff_resp.status_code == 200

    admin_resp = client.get("/api/v1/products", headers=admin_hdr)
    assert admin_resp.status_code == 200

    # Staff trying to create product -> 403
    staff_post = client.post(
        "/api/v1/products",
        headers=staff_hdr,
        json={"name": "Staff Prod", "sales_price": "100.00"},
    )
    assert staff_post.status_code == 403

    # Admin creating product -> 201
    admin_post = client.post(
        "/api/v1/products",
        headers=admin_hdr,
        json={"name": "Admin Prod", "sku": "ADMIN-PROD-1", "sales_price": "100.00"},
    )
    assert admin_post.status_code == 201
    prod_id = admin_post.json()["id"]

    # 2. Taxes: Staff can read, Admin can write
    staff_tax_post = client.post(
        "/api/v1/taxes",
        headers=staff_hdr,
        json={"name": "Tax 1", "rate_percent": "10.00"},
    )
    assert staff_tax_post.status_code == 403

    admin_tax_post = client.post(
        "/api/v1/taxes",
        headers=admin_hdr,
        json={"name": "Admin Tax 18", "rate_percent": "18.00"},
    )
    assert admin_tax_post.status_code == 201

    # 3. Plans: Staff can read, Admin can write
    admin_plan = client.post(
        "/api/v1/plans",
        headers=admin_hdr,
        json={"name": "Admin Plan M", "billing_period": "monthly", "price": "500.00"},
    )
    assert admin_plan.status_code == 201

    # 4. Discounts: Staff can read, Admin can write
    today = datetime.now(UTC).date()
    admin_disc = client.post(
        "/api/v1/discounts",
        headers=admin_hdr,
        json={
            "name": "Admin Flat 100",
            "type": "fixed",
            "value": "100.00",
            "start_date": today.isoformat(),
            "end_date": (today + timedelta(days=30)).isoformat(),
            "applies_to": "subscription",
        },
    )
    assert admin_disc.status_code == 201

    # 5. Lookups & Pricing preview accessible by admin & staff, forbidden for customer
    staff_lookups = client.get("/api/v1/catalog/lookups", headers=staff_hdr)
    assert staff_lookups.status_code == 200

    cust_lookups = client.get("/api/v1/catalog/lookups", headers=cust_hdr)
    assert cust_lookups.status_code == 403

    staff_preview = client.post(
        "/api/v1/pricing/preview",
        headers=staff_hdr,
        json={"lines": [{"product_id": prod_id, "quantity": 1}]},
    )
    assert staff_preview.status_code == 200


# ------------------------------------------------------------------------------
# 2. Unique & Check Constraints -> 409 & 422
# ------------------------------------------------------------------------------


def test_unique_sku_conflict(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)
    # Create product 1
    r1 = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "Prod A", "sku": "UNIQUE-SKU-1", "sales_price": "100.00"},
    )
    assert r1.status_code == 201

    # Create product 2 with same SKU -> 409 Conflict
    r2 = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "Prod B", "sku": "UNIQUE-SKU-1", "sales_price": "200.00"},
    )
    assert r2.status_code == 409
    err = r2.json()["error"]
    assert err["code"] == "SKU_ALREADY_EXISTS"


def test_unique_variant_conflict(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)
    prod = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "ERP Prod", "sku": "ERP-VAR-TEST", "sales_price": "1000.00"},
    ).json()

    # Add variant 1: Brand = Odoo
    v1 = client.post(
        f"/api/v1/products/{prod['id']}/variants",
        headers=hdr,
        json={"attribute": "Brand", "value": "Odoo", "extra_price": "560.00"},
    )
    assert v1.status_code == 201

    # Add duplicate variant: Brand = Odoo -> 409 Conflict
    v2 = client.post(
        f"/api/v1/products/{prod['id']}/variants",
        headers=hdr,
        json={"attribute": "Brand", "value": "Odoo", "extra_price": "560.00"},
    )
    assert v2.status_code == 409
    assert v2.json()["error"]["code"] == "VARIANT_ALREADY_EXISTS"


def test_check_constraints_validation(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)

    # Negative price rejected (422)
    bad_price = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "Bad Prod", "sales_price": "-10.00"},
    )
    assert bad_price.status_code == 422

    # Tax rate > 100% rejected (422)
    bad_tax = client.post(
        "/api/v1/taxes",
        headers=hdr,
        json={"name": "Bad Tax", "rate_percent": "150.00"},
    )
    assert bad_tax.status_code == 422

    # Discount end_date < start_date rejected (422)
    today = datetime.now(UTC).date()
    bad_disc = client.post(
        "/api/v1/discounts",
        headers=hdr,
        json={
            "name": "Bad Dates",
            "type": "percentage",
            "value": "10.00",
            "start_date": today.isoformat(),
            "end_date": (today - timedelta(days=1)).isoformat(),
            "applies_to": "subscription",
        },
    )
    assert bad_disc.status_code == 422


# ------------------------------------------------------------------------------
# 3. Archiving & Restoring (Soft Delete)
# ------------------------------------------------------------------------------


def test_archive_and_restore_lifecycle(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)
    # Create product
    prod = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "Lifecycle Prod", "sku": "LIFE-PROD", "sales_price": "50.00"},
    ).json()
    assert prod["is_active"] is True

    # Archive product
    archived = client.post(f"/api/v1/products/{prod['id']}/archive", headers=hdr)
    assert archived.status_code == 200
    assert archived.json()["is_active"] is False

    # Restore product
    restored = client.post(f"/api/v1/products/{prod['id']}/restore", headers=hdr)
    assert restored.status_code == 200
    assert restored.json()["is_active"] is True


# ------------------------------------------------------------------------------
# 4. Referenced-Archive Conflicts (409)
# ------------------------------------------------------------------------------


def test_referenced_archive_conflict(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)

    # 1. Create plan
    plan = client.post(
        "/api/v1/plans",
        headers=hdr,
        json={"name": "Template Plan Ref", "billing_period": "monthly", "price": "100.00"},
    ).json()

    # 2. Create product & variant
    prod = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "Ref Prod", "sku": "REF-PROD-1", "sales_price": "500.00"},
    ).json()

    var = client.post(
        f"/api/v1/products/{prod['id']}/variants",
        headers=hdr,
        json={"attribute": "Edition", "value": "Pro", "extra_price": "100.00"},
    ).json()

    # 3. Create active quotation template with line referencing this product & variant
    tmpl = client.post(
        "/api/v1/quotation-templates",
        headers=hdr,
        json={
            "name": "Active Template Ref Check",
            "plan_id": plan["id"],
            "validity_days": 30,
            "lines": [
                {
                    "product_id": prod["id"],
                    "quantity": 1,
                    "variant_ids": [var["id"]],
                }
            ],
        },
    ).json()
    assert tmpl["is_active"] is True

    # 4. Attempt to archive product -> Must fail with 409 naming the template
    arch_prod = client.post(f"/api/v1/products/{prod['id']}/archive", headers=hdr)
    assert arch_prod.status_code == 409
    assert arch_prod.json()["error"]["code"] == "REFERENCED_BY_ACTIVE_TEMPLATE"
    assert "Active Template Ref Check" in arch_prod.json()["error"]["message"]

    # 5. Attempt to archive variant -> Must fail with 409
    arch_var = client.post(
        f"/api/v1/products/{prod['id']}/variants/{var['id']}/archive", headers=hdr
    )
    assert arch_var.status_code == 409
    assert arch_var.json()["error"]["code"] == "REFERENCED_BY_ACTIVE_TEMPLATE"

    # 6. Attempt to archive plan -> Must fail with 409
    arch_plan = client.post(f"/api/v1/plans/{plan['id']}/archive", headers=hdr)
    assert arch_plan.status_code == 409
    assert arch_plan.json()["error"]["code"] == "REFERENCED_BY_ACTIVE_TEMPLATE"

    # 7. Now archive the template -> after that, archiving product succeeds!
    client.post(f"/api/v1/quotation-templates/{tmpl['id']}/archive", headers=hdr)
    arch_prod_ok = client.post(f"/api/v1/products/{prod['id']}/archive", headers=hdr)
    assert arch_prod_ok.status_code == 200
    assert arch_prod_ok.json()["is_active"] is False


# ------------------------------------------------------------------------------
# 5. Template Validations
# ------------------------------------------------------------------------------


def test_template_validations(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)

    plan = client.post(
        "/api/v1/plans",
        headers=hdr,
        json={
            "name": "Min Qty 5 Plan",
            "billing_period": "yearly",
            "price": "1000.00",
            "min_quantity": 5,
        },
    ).json()

    prod = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "Prod For Template", "sku": "PROD-TMPL-VAL", "sales_price": "200.00"},
    ).json()

    # Line qty < plan min_quantity (qty 2 < plan min 5) -> 422
    bad_line = client.post(
        "/api/v1/quotation-templates",
        headers=hdr,
        json={
            "name": "Bad Qty Template",
            "plan_id": plan["id"],
            "lines": [{"product_id": prod["id"], "quantity": 2}],
        },
    )
    assert bad_line.status_code == 422

    # Archived product cannot be added to template
    client.post(f"/api/v1/products/{prod['id']}/archive", headers=hdr)
    bad_arch_prod = client.post(
        "/api/v1/quotation-templates",
        headers=hdr,
        json={
            "name": "Archived Prod Template",
            "plan_id": plan["id"],
            "lines": [{"product_id": prod["id"], "quantity": 5}],
        },
    )
    assert bad_arch_prod.status_code == 422


# ------------------------------------------------------------------------------
# 6. Keyset Pagination & Search
# ------------------------------------------------------------------------------


def test_keyset_pagination_and_tamper(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)

    # Create 5 products
    for i in range(5):
        client.post(
            "/api/v1/products",
            headers=hdr,
            json={
                "name": f"Paging Prod {i}",
                "sku": f"PAGE-SKU-{i}",
                "sales_price": f"{10 * (i + 1)}.00",
            },
        )

    # Fetch page with limit=2
    p1 = client.get("/api/v1/products?limit=2", headers=hdr).json()
    assert len(p1["items"]) == 2
    assert p1["has_more"] is True
    assert p1["next_cursor"] is not None

    # Fetch page 2 using cursor
    p2 = client.get(f"/api/v1/products?limit=2&cursor={p1['next_cursor']}", headers=hdr).json()
    assert len(p2["items"]) == 2
    # Ensure items are distinct from page 1
    p1_ids = {item["id"] for item in p1["items"]}
    p2_ids = {item["id"] for item in p2["items"]}
    assert len(p1_ids.intersection(p2_ids)) == 0

    # Tampered cursor -> 400 Bad Request
    tampered = client.get("/api/v1/products?cursor=not-a-valid-cursor-string", headers=hdr)
    assert tampered.status_code == 400
    assert tampered.json()["error"]["code"] == "INVALID_CURSOR"

    # Search filter 'q'
    search_res = client.get("/api/v1/products?q=PAGE-SKU-3", headers=hdr).json()
    assert len(search_res["items"]) == 1
    assert search_res["items"][0]["sku"] == "PAGE-SKU-3"


# ------------------------------------------------------------------------------
# 7. Audit Log Writes with Before/After
# ------------------------------------------------------------------------------


def test_audit_log_recorded_on_mutation(
    client: TestClient, admin_user, auth_headers, db_session: Session
):
    hdr = auth_headers(admin_user)

    # Create product
    res = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "Audit Test Prod", "sku": "AUDIT-PROD-1", "sales_price": "300.00"},
    ).json()

    # Query audit log
    logs = list(
        db_session.scalars(
            select(AuditLog).where(
                AuditLog.entity_type == "product",
                AuditLog.entity_id == res["id"],
            )
        ).all()
    )
    assert len(logs) >= 1
    create_log = next(log for log in logs if log.action == "catalog.product.create")
    assert create_log.actor_user_id == admin_user.id
    assert create_log.metadata_["after"]["name"] == "Audit Test Prod"
    assert create_log.metadata_["after"]["sku"] == "AUDIT-PROD-1"


# ------------------------------------------------------------------------------
# 8. Pricing Preview Integration
# ------------------------------------------------------------------------------


def test_pricing_preview_integration(client: TestClient, admin_user, auth_headers):
    hdr = auth_headers(admin_user)

    # 1. Product (1000.00) with Odoo variant (+560.00) = 1560.00
    prod = client.post(
        "/api/v1/products",
        headers=hdr,
        json={"name": "ERP Core", "sku": "ERP-PREV", "sales_price": "1000.00"},
    ).json()

    var = client.post(
        f"/api/v1/products/{prod['id']}/variants",
        headers=hdr,
        json={"attribute": "Brand", "value": "Odoo", "extra_price": "560.00"},
    ).json()

    # 2. GST 18% tax
    client.post(
        "/api/v1/taxes",
        headers=hdr,
        json={"name": "GST 18% Test", "rate_percent": "18.00"},
    ).json()

    # 3. Monthly Plan 800.00
    plan = client.post(
        "/api/v1/plans",
        headers=hdr,
        json={"name": "Preview Plan", "billing_period": "monthly", "price": "800.00"},
    ).json()

    # 4. Preview pricing
    resp = client.post(
        "/api/v1/pricing/preview",
        headers=hdr,
        json={
            "plan_id": plan["id"],
            "lines": [
                {
                    "product_id": prod["id"],
                    "variant_ids": [var["id"]],
                    "quantity": 2,
                }
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    # Unit price = 1560.00, qty = 2 -> subtotal = 3120.00
    line0 = data["lines"][0]
    assert line0["unit_price"] == "1560.00"
    assert line0["quantity"] == 2
    assert line0["subtotal"] == "3120.00"
    # Plan recurring line = 800.00
    assert data["plan_line"] is not None
    assert data["plan_line"]["subtotal"] == "800.00"

    # Subtotal = 3120.00 + 800.00 = 3920.00
    assert data["subtotal"] == "3920.00"
    # Tax = 18% of 3120 (561.60) + 18% of 800 (144.00) = 705.60
    assert data["tax_total"] == "705.60"
    # Grand total = 3920.00 + 705.60 = 4625.60
    assert data["grand_total"] == "4625.60"
