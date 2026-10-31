"""
Command line interface for Brightloop management tasks:
- create-admin: Create an initial system administrator
- preview-emails: Render all Jinja2 email templates to HTML files for inspection
"""

import argparse
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from app.core.config import settings
from app.core.logging import logger, setup_logging
from app.core.security import hash_password, validate_password_policy
from app.db.session import SessionLocal
from app.models.discount import DiscountAppliesTo, DiscountType
from app.models.plan import BillingPeriod
from app.models.product import ProductType
from app.models.tax import TaxScope
from app.models.user import UserRole
from app.repositories import (
    discount_repo,
    plan_repo,
    product_repo,
    quotation_template_repo,
    tax_repo,
    user_repo,
)
from app.services.email.email_service import email_service


def auto_bootstrap_admin(session_factory=None) -> None:
    """
    Automatically creates the initial admin user on startup IF:
    1. No active admin currently exists in the database, AND
    2. ADMIN_EMAIL and ADMIN_PASSWORD are provided in configuration/environment.
    """
    if not settings.ADMIN_EMAIL or not settings.ADMIN_PASSWORD:
        return

    factory = session_factory or SessionLocal
    with factory() as session:
        active_admins = user_repo.count_active_admins(session)
        if active_admins > 0:
            return

        email = settings.ADMIN_EMAIL.strip().lower()
        password = settings.ADMIN_PASSWORD

        # Validate password policy
        unmet = validate_password_policy(password)
        if unmet:
            logger.error(
                "Cannot bootstrap initial admin user: password does not satisfy policy. "
                f"Unmet rules: {unmet}"
            )
            return

        existing_user = user_repo.get_by_email(session, email)
        if existing_user:
            logger.warning(
                f"User with bootstrap email {email} already exists; skipping auto-bootstrap."
            )
            return

        hashed = hash_password(password)
        now = datetime.now(UTC)
        admin = user_repo.create_user(
            session=session,
            email=email,
            password_hash=hashed,
            full_name="System Administrator",
            role=UserRole.ADMIN,
            is_active=True,
            email_verified_at=now,
        )
        session.commit()
        logger.info(
            f"Successfully auto-bootstrapped initial admin user: {admin.email} (id={admin.id})"
        )


def create_admin_command(args: argparse.Namespace) -> None:
    """CLI command to create a new administrator interactively or via arguments."""
    setup_logging(settings.LOG_LEVEL)

    email = (args.email or settings.ADMIN_EMAIL or "").strip().lower()
    name = (args.name or "System Administrator").strip()
    password = args.password or settings.ADMIN_PASSWORD or ""

    if not email:
        email = input("Enter admin email: ").strip().lower()
    if not password:
        import getpass

        password = getpass.getpass("Enter admin password: ")

    unmet = validate_password_policy(password)
    if unmet:
        print("\n[ERROR] Password does not satisfy policy:")
        for rule in unmet:
            print(f"  - {rule}")
        sys.exit(1)

    with SessionLocal() as session:
        existing = user_repo.get_by_email(session, email)
        if existing:
            print(f"\n[ERROR] A user with email '{email}' already exists.")
            sys.exit(1)

        hashed = hash_password(password)
        admin = user_repo.create_user(
            session=session,
            email=email,
            password_hash=hashed,
            full_name=name,
            role=UserRole.ADMIN,
            is_active=True,
            email_verified_at=datetime.now(UTC),
        )
        session.commit()
        print(f"\n[SUCCESS] Created administrator account: {admin.email} (ID: {admin.id})")


def preview_emails_command(args: argparse.Namespace) -> None:
    """Renders all Jinja2 email templates to static HTML files for visual review."""
    output_dir = Path(args.output or "dist/email_previews").resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    sample_contexts = {
        "verify_email": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "token": "sample-token-verify-1234567890abcdef",
        },
        "welcome": {
            "name": "Jane Doe",
            "email": "jane@example.com",
        },
        "password_reset": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "token": "sample-token-reset-1234567890abcdef",
        },
        "password_changed": {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "changed_at": datetime.now(UTC).strftime("%B %d, %Y at %H:%M UTC"),
        },
        "staff_invite": {
            "name": "Alex Smith",
            "email": "alex@example.com",
            "role": "Staff Specialist",
            "inviter_name": "Sarah Connor (Admin)",
            "token": "sample-token-invite-1234567890abcdef",
        },
        "portal_invite": {
            "name": "Peter Gibbons",
            "email": "peter@initech.com",
            "token": "sample-token-portal-1234567890abcdef",
            "expires_in_days": 7,
        },
        "quotation_sent": {
            "customer_name": "Peter Gibbons",
            "number": "SUB-000001",
            "plan_name": "Monthly Growth Plan",
            "valid_until": "November 30, 2026",
            "currency": "INR",
            "grand_total": "1800.00",
            "portal_url": "https://brightloop.example.com/portal",
            "lines": [
                {"product_name": "Flagship CRM Software", "quantity": 1, "unit_price": "1000.00"},
                {"product_name": "Analytics Add-on", "quantity": 1, "unit_price": "250.00"},
            ],
        },
        "subscription_confirmed": {
            "customer_name": "Peter Gibbons",
            "number": "SUB-000001",
            "plan_name": "Monthly Growth Plan",
            "start_date": "November 01, 2026",
            "expiry_date": "November 01, 2027",
            "currency": "INR",
            "grand_total": "1800.00",
        },
        "subscription_closed": {
            "customer_name": "Peter Gibbons",
            "number": "SUB-000001",
            "plan_name": "Monthly Growth Plan",
            "close_reason": "completed",
            "closed_at": "October 31, 2026",
        },
    }

    print(f"\nRendering email previews to: {output_dir}")
    for template_name, context in sample_contexts.items():
        html_out, text_out = email_service.render(template_name, context)

        html_file = output_dir / f"{template_name}.html"
        text_file = output_dir / f"{template_name}.txt"

        html_file.write_text(html_out, encoding="utf-8")
        text_file.write_text(text_out, encoding="utf-8")
        print(f"  ✓ {template_name} -> {html_file.name} / {text_file.name}")

    print("\nPreview generation complete. Open any .html file in your browser to inspect.")


def seed_catalog_command(args: argparse.Namespace) -> None:
    if settings.ENVIRONMENT == "production" and not getattr(args, "force", False):
        print(
            "ERROR: Refusing to seed catalog in production environment without --force.",
            file=sys.stderr,
        )
        sys.exit(1)

    print("\n--- Brightloop Software: Seeding Catalog ---")
    today = datetime.now(UTC).date()

    with SessionLocal() as session:
        # 1. Taxes
        tax_defs = [
            {
                "name": "GST 18%",
                "rate_percent": Decimal("18.00"),
                "price_included": False,
                "scope": TaxScope.ALL,
                "product_types": None,
            },
            {
                "name": "GST 5% (Add-ons)",
                "rate_percent": Decimal("5.00"),
                "price_included": False,
                "scope": TaxScope.PRODUCT_TYPES,
                "product_types": ["add_on"],
            },
            {
                "name": "VAT 12% (Inclusive)",
                "rate_percent": Decimal("12.00"),
                "price_included": True,
                "scope": TaxScope.ALL,
                "product_types": None,
            },
        ]
        seeded_taxes = {}
        for tdef in tax_defs:
            existing = tax_repo.get_by_name(session, tdef["name"])
            if not existing:
                existing = tax_repo.create_tax(
                    session=session,
                    name=tdef["name"],
                    rate_percent=tdef["rate_percent"],
                    price_included=tdef["price_included"],
                    scope=tdef["scope"],
                    product_types=tdef["product_types"],
                )
                print(f"  ✓ Created Tax: {existing.name} ({existing.rate_percent}%)")
            else:
                print(f"  • Existing Tax: {existing.name}")
            seeded_taxes[existing.name] = existing

        # 2. Products & Variants
        prod_defs = [
            {
                "name": "Flagship CRM Software",
                "sku": "CRM-PRO",
                "type": ProductType.SOFTWARE,
                "sales_price": Decimal("1000.00"),
                "cost_price": Decimal("200.00"),
                "notes": "Full-featured customer relationship management platform",
                "variants": [],
            },
            {
                "name": "Analytics Add-on",
                "sku": "ADDON-ANALYTICS",
                "type": ProductType.ADD_ON,
                "sales_price": Decimal("250.00"),
                "cost_price": Decimal("50.00"),
                "notes": "Real-time analytics and funnel tracking",
                "variants": [],
            },
            {
                "name": "Premium Support Add-on",
                "sku": "ADDON-SUPPORT",
                "type": ProductType.ADD_ON,
                "sales_price": Decimal("500.00"),
                "cost_price": Decimal("150.00"),
                "notes": "24/7 dedicated engineering support with 1hr SLA",
                "variants": [],
            },
            {
                "name": "ERP Suite",
                "sku": "ERP-SUITE",
                "type": ProductType.SOFTWARE,
                "sales_price": Decimal("1000.00"),
                "cost_price": Decimal("300.00"),
                "notes": "Enterprise Resource Planning core suite",
                "variants": [
                    {"attribute": "Brand", "value": "Odoo", "extra_price": Decimal("560.00")},
                    {"attribute": "Brand", "value": "SAP", "extra_price": Decimal("900.00")},
                    {"attribute": "Brand", "value": "Zoho", "extra_price": Decimal("0.00")},
                ],
            },
        ]
        seeded_products = {}
        for pdef in prod_defs:
            existing = product_repo.get_by_sku(session, pdef["sku"])
            if not existing:
                existing = product_repo.create_product(
                    session=session,
                    name=pdef["name"],
                    sku=pdef["sku"],
                    type=pdef["type"],
                    sales_price=pdef["sales_price"],
                    cost_price=pdef["cost_price"],
                    notes=pdef["notes"],
                )
                for v in pdef["variants"]:
                    product_repo.create_variant(
                        session=session,
                        product_id=existing.id,
                        attribute=v["attribute"],
                        value=v["value"],
                        extra_price=v["extra_price"],
                    )
                print(
                    f"  ✓ Created Product: {existing.name} (SKU: {existing.sku}) with "
                    f"{len(pdef['variants'])} variants"
                )
            else:
                print(f"  • Existing Product: {existing.name} (SKU: {existing.sku})")
            seeded_products[existing.sku] = existing

        session.flush()

        # 3. Discounts
        crm_prod = seeded_products.get("CRM-PRO")
        disc_defs = [
            {
                "name": "CRM Volume Discount 10%",
                "type": DiscountType.PERCENTAGE,
                "value": Decimal("10.00"),
                "min_quantity": 10,
                "min_purchase_amount": None,
                "start_date": today - timedelta(days=30),
                "end_date": today + timedelta(days=365),
                "applies_to": DiscountAppliesTo.PRODUCTS,
                "product_ids": [crm_prod.id] if crm_prod else [],
                "usage_limit": None,
                "times_used": 0,
            },
            {
                "name": "Enterprise Subscription Discount 500",
                "type": DiscountType.FIXED,
                "value": Decimal("500.00"),
                "min_quantity": None,
                "min_purchase_amount": Decimal("10000.00"),
                "start_date": today - timedelta(days=30),
                "end_date": today + timedelta(days=365),
                "applies_to": DiscountAppliesTo.SUBSCRIPTION,
                "product_ids": [],
                "usage_limit": None,
                "times_used": 0,
            },
            {
                "name": "Summer Flash Sale (Expired)",
                "type": DiscountType.PERCENTAGE,
                "value": Decimal("20.00"),
                "min_quantity": None,
                "min_purchase_amount": None,
                "start_date": today - timedelta(days=60),
                "end_date": today - timedelta(days=1),
                "applies_to": DiscountAppliesTo.SUBSCRIPTION,
                "product_ids": [],
                "usage_limit": None,
                "times_used": 0,
            },
            {
                "name": "Early Adopter Flat 1000 (Exhausted)",
                "type": DiscountType.FIXED,
                "value": Decimal("1000.00"),
                "min_quantity": None,
                "min_purchase_amount": None,
                "start_date": today - timedelta(days=30),
                "end_date": today + timedelta(days=30),
                "applies_to": DiscountAppliesTo.SUBSCRIPTION,
                "product_ids": [],
                "usage_limit": 5,
                "times_used": 5,
            },
        ]
        seeded_discounts = {}
        for ddef in disc_defs:
            existing = discount_repo.get_by_name(session, ddef["name"])
            if not existing:
                existing = discount_repo.create_discount(
                    session=session,
                    name=ddef["name"],
                    type=ddef["type"],
                    value=ddef["value"],
                    start_date=ddef["start_date"],
                    end_date=ddef["end_date"],
                    applies_to=ddef["applies_to"],
                    min_purchase_amount=ddef["min_purchase_amount"],
                    min_quantity=ddef["min_quantity"],
                    usage_limit=ddef["usage_limit"],
                    product_ids=ddef["product_ids"],
                )
                if ddef["times_used"] > 0:
                    existing.times_used = ddef["times_used"]
                    session.flush()
                print(f"  ✓ Created Discount: {existing.name} (Status: {existing.derived_state})")
            else:
                print(f"  • Existing Discount: {existing.name}")
            seeded_discounts[existing.name] = existing

        # 4. Plans
        plan_defs = [
            {
                "name": "Daily Flexible Plan",
                "billing_period": BillingPeriod.DAILY,
                "price": Decimal("50.00"),
                "min_quantity": 1,
                "description": "Short-term trial or day-to-day burst capacity",
                "auto_close": True,
                "closable": True,
                "pausable": True,
                "renewable": True,
            },
            {
                "name": "Weekly Starter Plan",
                "billing_period": BillingPeriod.WEEKLY,
                "price": Decimal("250.00"),
                "min_quantity": 1,
                "description": "Sprint-based projects and short development cycles",
                "auto_close": False,
                "closable": True,
                "pausable": True,
                "renewable": True,
            },
            {
                "name": "Monthly Growth Plan",
                "billing_period": BillingPeriod.MONTHLY,
                "price": Decimal("800.00"),
                "min_quantity": 1,
                "description": "Standard business plan with monthly recurring invoicing",
                "auto_close": False,
                "closable": True,
                "pausable": True,
                "renewable": True,
            },
            {
                "name": "Yearly Enterprise Plan",
                "billing_period": BillingPeriod.YEARLY,
                "price": Decimal("8000.00"),
                "min_quantity": 5,
                "description": "Annual contract with volume tiering and priority features",
                "auto_close": False,
                "closable": False,
                "pausable": False,
                "renewable": True,
            },
        ]
        seeded_plans = {}
        for pldef in plan_defs:
            existing = plan_repo.get_by_name(session, pldef["name"])
            if not existing:
                existing = plan_repo.create_plan(
                    session=session,
                    name=pldef["name"],
                    billing_period=pldef["billing_period"],
                    price=pldef["price"],
                    min_quantity=pldef["min_quantity"],
                    description=pldef["description"],
                    auto_close=pldef["auto_close"],
                    closable=pldef["closable"],
                    pausable=pldef["pausable"],
                    renewable=pldef["renewable"],
                )
                print(f"  ✓ Created Plan: {existing.name} ({existing.billing_period.value})")
            else:
                print(f"  • Existing Plan: {existing.name}")
            seeded_plans[existing.name] = existing

        # 5. Quotation Templates
        monthly_plan = seeded_plans.get("Monthly Growth Plan")
        yearly_plan = seeded_plans.get("Yearly Enterprise Plan")
        analytics_prod = seeded_products.get("ADDON-ANALYTICS")
        support_prod = seeded_products.get("ADDON-SUPPORT")
        erp_prod = seeded_products.get("ERP-SUITE")

        # Find Odoo variant for ERP product
        odoo_variant_id = None
        if erp_prod:
            for v in erp_prod.variants:
                if v.attribute.lower() == "brand" and v.value.lower() == "odoo":
                    odoo_variant_id = v.id
                    break

        tmpl1_name = "Standard Business Solution"
        tmpl1 = quotation_template_repo.get_by_name(session, tmpl1_name)
        if not tmpl1 and monthly_plan and crm_prod and analytics_prod:
            tmpl1 = quotation_template_repo.create_template(
                session=session,
                name=tmpl1_name,
                plan_id=monthly_plan.id,
                validity_days=30,
                description="Standard SME bundle with CRM and Analytics",
            )
            quotation_template_repo.add_line(
                session=session,
                template_id=tmpl1.id,
                product_id=crm_prod.id,
                quantity=1,
                sort_order=0,
            )
            quotation_template_repo.add_line(
                session=session,
                template_id=tmpl1.id,
                product_id=analytics_prod.id,
                quantity=1,
                sort_order=1,
            )
            print(f"  ✓ Created Quotation Template: {tmpl1.name} (2 lines)")
        elif tmpl1:
            print(f"  • Existing Quotation Template: {tmpl1.name}")

        tmpl2_name = "Enterprise ERP + Premium Support Solution"
        tmpl2 = quotation_template_repo.get_by_name(session, tmpl2_name)
        if not tmpl2 and yearly_plan and erp_prod and support_prod:
            tmpl2 = quotation_template_repo.create_template(
                session=session,
                name=tmpl2_name,
                plan_id=yearly_plan.id,
                validity_days=60,
                description="Enterprise bundle with Odoo ERP and dedicated 24/7 support",
            )
            quotation_template_repo.add_line(
                session=session,
                template_id=tmpl2.id,
                product_id=erp_prod.id,
                quantity=5,  # >= yearly_plan min_quantity (5)
                variant_ids=[odoo_variant_id] if odoo_variant_id else None,
                sort_order=0,
            )
            quotation_template_repo.add_line(
                session=session,
                template_id=tmpl2.id,
                product_id=support_prod.id,
                quantity=5,
                sort_order=1,
            )
            print(f"  ✓ Created Quotation Template: {tmpl2.name} (2 lines)")
        elif tmpl2:
            print(f"  • Existing Quotation Template: {tmpl2.name}")

        # 6. Payment Terms
        from app.db.seeds import seed_payment_terms

        seed_payment_terms(session)

        session.commit()

    print("\n--- Catalog Seeding Complete! ---")


def seed_demo_command(args: argparse.Namespace) -> None:
    if settings.ENVIRONMENT == "production" and not getattr(args, "force", False):
        print("ERROR: Refusing to seed demo data in production without --force.", file=sys.stderr)
        sys.exit(1)

    # First ensure catalog and payment terms are present
    seed_catalog_command(args)

    from app.db.seeds import seed_demo_data

    with SessionLocal() as session:
        seed_demo_data(session)


def stripe_simulate_payment_command(args: argparse.Namespace) -> None:
    import uuid

    from app.services.stripe_service import stripe_service

    invoice_id = uuid.UUID(args.invoice_id)
    with SessionLocal() as db:
        res = stripe_service.simulate_payment(db, invoice_id)
        print(f"Simulation result: {res}")


def backfill_metrics_command(args: argparse.Namespace) -> None:
    from app.core.clock import clock
    from app.services.dashboard_service import dashboard_service

    days = getattr(args, "days", 180) or 180
    today = clock.today()
    start = today - timedelta(days=days)
    with SessionLocal() as db:
        cnt = dashboard_service.backfill_daily_metrics(db, start, today)
        print(f"Successfully backfilled {cnt} days of metrics from {start} to {today}")


def send_reminders_command(_args: argparse.Namespace) -> None:
    from app.services.reminder_service import reminder_service

    with SessionLocal() as db:
        cnt = reminder_service.send_overdue_reminders(db)
        print(f"Sent {cnt} overdue reminders")


def seed_bulk_command(args: argparse.Namespace) -> None:
    if settings.ENVIRONMENT == "production" and not getattr(args, "force", False):
        print("ERROR: Refusing to run bulk seed in production without --force.", file=sys.stderr)
        sys.exit(1)

    # Ensure catalog is present
    seed_catalog_command(args)

    from app.db.seeds import seed_bulk_data

    customers_count = getattr(args, "customers", 2000) or 2000
    subscriptions_count = getattr(args, "subscriptions", 5000) or 5000
    seed_val = getattr(args, "seed", 42) or 42
    history_months = getattr(args, "billing_history_months", 6) or 6

    with SessionLocal() as session:
        seed_bulk_data(
            session=session,
            num_customers=customers_count,
            num_subscriptions=subscriptions_count,
            random_seed=seed_val,
            billing_history_months=history_months,
        )


def run_lifecycle_command(_args: argparse.Namespace) -> None:
    setup_logging(settings.LOG_LEVEL)
    from app.services.lifecycle_service import lifecycle_service

    print("\n--- Running Brightloop Subscription Lifecycle Jobs ---")
    results = lifecycle_service.run_lifecycle_jobs()
    print(f"Results: {results}")
    print("--- Lifecycle Jobs Complete ---\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Brightloop CLI tools")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # create-admin
    admin_parser = subparsers.add_parser("create-admin", help="Create an administrator user")
    admin_parser.add_argument("--email", help="Administrator email address")
    admin_parser.add_argument("--password", help="Administrator password")
    admin_parser.add_argument("--name", help="Administrator full name")

    # preview-emails
    email_parser = subparsers.add_parser(
        "preview-emails", help="Render email templates for preview"
    )
    email_parser.add_argument(
        "--output", help="Output directory path (default: dist/email_previews)"
    )

    # seed-catalog
    catalog_parser = subparsers.add_parser(
        "seed-catalog",
        help="Seed default catalog (products, variants, taxes, discounts, plans, templates)",
    )
    catalog_parser.add_argument(
        "--force", action="store_true", help="Force seeding even in production environment"
    )

    # seed-demo
    demo_parser = subparsers.add_parser(
        "seed-demo",
        help="Seed demo data (customers, subscriptions across all states, renewal pair)",
    )
    demo_parser.add_argument(
        "--force", action="store_true", help="Force seeding even in production environment"
    )

    # seed-bulk
    bulk_parser = subparsers.add_parser(
        "seed-bulk",
        help="Seed large-scale benchmark data (default: 2,000 customers, 5,000 subscriptions)",
    )
    bulk_parser.add_argument(
        "--customers", type=int, default=2000, help="Number of customers to seed (default: 2000)"
    )
    bulk_parser.add_argument(
        "--subscriptions",
        type=int,
        default=5000,
        help="Number of subscriptions to seed (default: 5000)",
    )
    bulk_parser.add_argument(
        "--billing-history-months",
        type=int,
        default=6,
        help="Months of simulated billing and payment history (default: 6)",
    )
    bulk_parser.add_argument(
        "--seed", type=int, default=42, help="Deterministic random seed (default: 42)"
    )
    bulk_parser.add_argument(
        "--force", action="store_true", help="Force seeding even in production environment"
    )

    # run-lifecycle
    subparsers.add_parser(
        "run-lifecycle",
        help="Run subscription lifecycle worker jobs (activate due, auto-close expired)",
    )

    # stripe-simulate-payment
    stripe_sim_parser = subparsers.add_parser(
        "stripe-simulate-payment",
        help="Simulate a signed Stripe webhook payment for an invoice",
    )
    stripe_sim_parser.add_argument("invoice_id", help="UUID of confirmed invoice to pay")

    # backfill-metrics
    metrics_parser = subparsers.add_parser(
        "backfill-metrics",
        help="Backfill daily_metrics snapshot table from historical data",
    )
    metrics_parser.add_argument(
        "--days",
        type=int,
        default=180,
        help="Number of days in the past to backfill (default: 180)",
    )

    # send-reminders
    subparsers.add_parser(
        "send-reminders",
        help="Run automated overdue reminder notifications",
    )

    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin_command(args)
    elif args.command == "preview-emails":
        preview_emails_command(args)
    elif args.command == "seed-catalog":
        seed_catalog_command(args)
    elif args.command == "seed-demo":
        seed_demo_command(args)
    elif args.command == "seed-bulk":
        seed_bulk_command(args)
    elif args.command == "run-lifecycle":
        run_lifecycle_command(args)
    elif args.command == "stripe-simulate-payment":
        stripe_simulate_payment_command(args)
    elif args.command == "backfill-metrics":
        backfill_metrics_command(args)
    elif args.command == "send-reminders":
        send_reminders_command(args)


if __name__ == "__main__":
    main()
