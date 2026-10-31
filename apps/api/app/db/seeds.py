"""
Database seed routines for Brightloop Software:
- Payment terms seeding (Immediate, Net 15, Net 30, Net 45)
- Demo data seeding: ~10 customers (one linked to portal login), subscriptions covering every state
- Bulk data seeding: deterministic bulk generation of 2,000 customers and 5,000 subscriptions
"""

import random
import uuid
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.clock import system_clock
from app.core.security import hash_password
from app.domain.pricing.engine import compute_unit_price
from app.models.customer import Customer
from app.models.invoice import Invoice, InvoiceStatus
from app.models.payment import Payment, PaymentMethod, PaymentStatus
from app.models.payment_term import PaymentTerm
from app.models.plan import Plan
from app.models.product import Product
from app.models.subscription import (
    Subscription,
    SubscriptionCloseReason,
    SubscriptionEvent,
    SubscriptionEventType,
    SubscriptionLine,
    SubscriptionStatus,
)
from app.models.user import UserRole
from app.repositories.customer_repo import customer_repo
from app.repositories.payment_term_repo import payment_term_repo
from app.repositories.plan_repo import plan_repo
from app.repositories.product_repo import product_repo
from app.repositories.subscription_repo import subscription_repo
from app.repositories.user_repo import user_repo


def seed_payment_terms(session: Session) -> dict[str, PaymentTerm]:
    """Ensures default payment terms exist: Immediate, Net 15, Net 30, Net 45."""
    terms_def = [
        {"name": "Immediate", "days_due": 0},
        {"name": "Net 15", "days_due": 15},
        {"name": "Net 30", "days_due": 30},
        {"name": "Net 45", "days_due": 45},
    ]
    seeded = {}
    for td in terms_def:
        term = payment_term_repo.get_by_name(session, td["name"])
        if not term:
            term = payment_term_repo.create(session, name=td["name"], days_due=td["days_due"])
            print(f"  ✓ Created Payment Term: {term.name} ({term.days_due} days)")
        else:
            print(f"  • Existing Payment Term: {term.name}")
        seeded[term.name] = term
    session.flush()
    return seeded


def seed_demo_data(session: Session) -> None:
    """
    Seeds comprehensive demo data:
    - Default payment terms
    - ~10 realistic customers (one linked to a verified portal user)
    - Subscriptions covering every situation:
      1. Draft
      2. Quotation (valid)
      3. Quotation (expired)
      4. Confirmed (start in future)
      5. Active
      6. Active + Paused
      7. Active expiring in 7 days
      8. Active past expiry with auto_close off
      9. Closed (completed)
      10. Closed (cancelled)
      11. Closed (customer_request)
      12. Closed (non_payment)
      13. Closed (other)
      14. Renewal pair (closed completed original + new draft renewal)
    Idempotent.
    """
    today = system_clock.today()
    now = system_clock.now()

    print("\n--- Brightloop Software: Seeding Demo Data ---")

    # 1. Payment Terms
    payment_terms = seed_payment_terms(session)
    immediate_term = payment_terms.get("Immediate")
    net30_term = payment_terms.get("Net 30") or immediate_term

    # 2. Portal User for Initech
    portal_email = "peter@initech.com"
    portal_user = user_repo.get_by_email(session, portal_email)
    if not portal_user:
        portal_user = user_repo.create_user(
            session=session,
            email=portal_email,
            password_hash=hash_password("Password123!"),
            full_name="Peter Gibbons",
            role=UserRole.CUSTOMER,
            is_active=True,
            email_verified_at=now,
        )
        print(f"  ✓ Created Customer Portal User: {portal_user.email}")
    else:
        print(f"  • Existing Portal User: {portal_user.email}")

    # 3. Customers (~10)
    customer_defs = [
        {
            "name": "Alice Smith",
            "company_name": "Acme Corporation",
            "email": "alice@acme.corp",
            "phone": "+1-555-0100",
            "tax_id": "27AAACA1234A1Z5",
            "user_id": None,
        },
        {
            "name": "Bob Jones",
            "company_name": "Globex Corporation",
            "email": "bob@globex.org",
            "phone": "+1-555-0101",
            "tax_id": "29AABCG4567B1Z2",
            "user_id": None,
        },
        {
            "name": "Peter Gibbons",
            "company_name": "Initech LLC",
            "email": portal_email,
            "phone": "+1-555-0102",
            "tax_id": "33AAACI9876C1Z9",
            "user_id": portal_user.id,
        },
        {
            "name": "Bruce Wayne",
            "company_name": "Wayne Enterprises",
            "email": "bruce@wayne.com",
            "phone": "+1-555-0103",
            "tax_id": "36AAACW1111D1Z1",
            "user_id": None,
        },
        {
            "name": "Tony Stark",
            "company_name": "Stark Industries",
            "email": "tony@stark.com",
            "phone": "+1-555-0104",
            "tax_id": "27AAACS2222E1Z3",
            "user_id": None,
        },
        {
            "name": "Miles Dyson",
            "company_name": "Cyberdyne Systems",
            "email": "miles@cyberdyne.com",
            "phone": "+1-555-0105",
            "tax_id": "06AAACD3333F1Z4",
            "user_id": None,
        },
        {
            "name": "Gavin Belson",
            "company_name": "Hooli Inc",
            "email": "gavin@hooli.com",
            "phone": "+1-555-0106",
            "tax_id": "19AAACH4444G1Z5",
            "user_id": None,
        },
        {
            "name": "Richard Hendricks",
            "company_name": "Pied Piper",
            "email": "richard@piedpiper.com",
            "phone": "+1-555-0107",
            "tax_id": "07AAACP5555H1Z6",
            "user_id": None,
        },
        {
            "name": "Albert Wesker",
            "company_name": "Umbrella Corp",
            "email": "albert@umbrella.com",
            "phone": "+1-555-0108",
            "tax_id": "24AAACU6666I1Z7",
            "user_id": None,
        },
        {
            "name": "William Bell",
            "company_name": "Massive Dynamic",
            "email": "william@massivedynamic.com",
            "phone": "+1-555-0109",
            "tax_id": "32AAACM7777J1Z8",
            "user_id": None,
        },
    ]

    seeded_customers: dict[str, Customer] = {}
    for cdef in customer_defs:
        cust = customer_repo.get_by_email(session, cdef["email"])
        if not cust:
            cust = customer_repo.create(
                session=session,
                name=cdef["name"],
                email=cdef["email"],
                company_name=cdef["company_name"],
                phone=cdef["phone"],
                tax_id=cdef["tax_id"],
                billing_address={
                    "street": "100 Innovation Way",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "postal_code": "560001",
                    "country": "India",
                },
                user_id=cdef["user_id"],
            )
            print(f"  ✓ Created Customer: {cust.name} ({cust.company_name})")
        else:
            if cdef["user_id"] and not cust.user_id:
                cust.user_id = cdef["user_id"]
                session.flush()
            print(f"  • Existing Customer: {cust.name} ({cust.company_name})")
        seeded_customers[cust.email] = cust

    # 4. Plans & Products
    growth_plan = plan_repo.get_by_name(session, "Monthly Growth Plan")
    enterprise_plan = plan_repo.get_by_name(session, "Yearly Enterprise Plan")
    daily_plan = plan_repo.get_by_name(session, "Daily Flexible Plan")

    crm_prod = product_repo.get_by_sku(session, "CRM-PRO")
    analytics_prod = product_repo.get_by_sku(session, "ADDON-ANALYTICS")
    product_repo.get_by_sku(session, "ADDON-SUPPORT")

    if not growth_plan or not enterprise_plan or not crm_prod:
        print("  ! Catalog items missing. Run `seed-catalog` first.")
        return

    # Helper to create lines and event
    def _attach_demo_lines(sub: Subscription, prod_list: list[tuple[Product, int]]) -> None:
        for idx, (prod, qty) in enumerate(prod_list):
            unit_price = compute_unit_price(product=prod, selected_variants=[], override=None)
            subscription_repo.create_line(
                session=session,
                subscription_id=sub.id,
                product_id=prod.id,
                quantity=qty,
                unit_price=unit_price,
                sort_order=idx,
            )
        # Snapshot estimate
        sub.subtotal = sum(p.sales_price * q for p, q in prod_list) + (
            sub.plan.price if sub.plan else Decimal("0.00")
        )
        sub.discount_total = Decimal("0.00")
        sub.tax_total = Decimal("0.00")
        sub.grand_total = sub.subtotal
        session.flush()

    # 5. Create Subscriptions for Every Scenario
    scenario_notes = [
        # 1. Draft
        (
            "DEMO-DRAFT",
            "alice@acme.corp",
            growth_plan,
            SubscriptionStatus.DRAFT,
            today,
            today + timedelta(days=365),
            {},
        ),
        # 2. Quotation (valid)
        (
            "DEMO-QUOTE-VALID",
            "bob@globex.org",
            growth_plan,
            SubscriptionStatus.QUOTATION,
            today,
            today + timedelta(days=365),
            {
                "quotation_date": today,
                "valid_until": today + timedelta(days=30),
            },
        ),
        # 3. Quotation (expired)
        (
            "DEMO-QUOTE-EXPIRED",
            "peter@initech.com",
            growth_plan,
            SubscriptionStatus.QUOTATION,
            today - timedelta(days=45),
            today + timedelta(days=320),
            {
                "quotation_date": today - timedelta(days=45),
                "valid_until": today - timedelta(days=15),
            },
        ),
        # 4. Confirmed (start in future)
        (
            "DEMO-CONFIRMED-FUTURE",
            "bruce@wayne.com",
            growth_plan,
            SubscriptionStatus.CONFIRMED,
            today + timedelta(days=10),
            today + timedelta(days=375),
            {
                "confirmed_at": now - timedelta(days=1),
            },
        ),
        # 5. Active
        (
            "DEMO-ACTIVE",
            "tony@stark.com",
            growth_plan,
            SubscriptionStatus.ACTIVE,
            today - timedelta(days=30),
            today + timedelta(days=335),
            {
                "confirmed_at": now - timedelta(days=31),
                "activated_at": now - timedelta(days=30),
                "next_billing_date": today - timedelta(days=30),
            },
        ),
        # 6. Active + Paused
        (
            "DEMO-ACTIVE-PAUSED",
            "miles@cyberdyne.com",
            growth_plan,
            SubscriptionStatus.ACTIVE,
            today - timedelta(days=60),
            today + timedelta(days=305),
            {
                "confirmed_at": now - timedelta(days=61),
                "activated_at": now - timedelta(days=60),
                "is_paused": True,
                "paused_at": now - timedelta(days=5),
                "next_billing_date": today - timedelta(days=60),
            },
        ),
        # 7. Active expiring in 7 days
        (
            "DEMO-ACTIVE-EXPIRING",
            "gavin@hooli.com",
            growth_plan,
            SubscriptionStatus.ACTIVE,
            today - timedelta(days=358),
            today + timedelta(days=7),
            {
                "confirmed_at": now - timedelta(days=359),
                "activated_at": now - timedelta(days=358),
                "next_billing_date": today + timedelta(days=7),
            },
        ),
        # 8. Active past expiry with auto_close off
        (
            "DEMO-ACTIVE-PAST-EXPIRY",
            "richard@piedpiper.com",
            growth_plan,
            SubscriptionStatus.ACTIVE,
            today - timedelta(days=400),
            today - timedelta(days=35),
            {
                "confirmed_at": now - timedelta(days=401),
                "activated_at": now - timedelta(days=400),
                "next_billing_date": today - timedelta(days=35),
            },
        ),
        # 9. Closed (completed)
        (
            "DEMO-CLOSED-COMPLETED",
            "albert@umbrella.com",
            daily_plan or growth_plan,
            SubscriptionStatus.CLOSED,
            today - timedelta(days=395),
            today - timedelta(days=30),
            {
                "confirmed_at": now - timedelta(days=396),
                "activated_at": now - timedelta(days=395),
                "closed_at": now - timedelta(days=29),
                "close_reason": SubscriptionCloseReason.COMPLETED.value,
                "close_note": "Subscription completed lifecycle",
            },
        ),
        # 10. Closed (cancelled)
        (
            "DEMO-CLOSED-CANCELLED",
            "william@massivedynamic.com",
            growth_plan,
            SubscriptionStatus.CLOSED,
            today - timedelta(days=20),
            today + timedelta(days=345),
            {
                "closed_at": now - timedelta(days=18),
                "close_reason": SubscriptionCloseReason.CANCELLED.value,
                "close_note": "Cancelled by client before kickoff",
            },
        ),
        # 11. Closed (customer_request)
        (
            "DEMO-CLOSED-CUST-REQ",
            "alice@acme.corp",
            growth_plan,
            SubscriptionStatus.CLOSED,
            today - timedelta(days=120),
            today + timedelta(days=245),
            {
                "confirmed_at": now - timedelta(days=121),
                "activated_at": now - timedelta(days=120),
                "closed_at": now - timedelta(days=60),
                "close_reason": SubscriptionCloseReason.CUSTOMER_REQUEST.value,
                "close_note": "Customer requested cancellation due to budget constraints",
            },
        ),
        # 12. Closed (non_payment)
        (
            "DEMO-CLOSED-NON-PAY",
            "bob@globex.org",
            growth_plan,
            SubscriptionStatus.CLOSED,
            today - timedelta(days=150),
            today + timedelta(days=215),
            {
                "confirmed_at": now - timedelta(days=151),
                "activated_at": now - timedelta(days=150),
                "closed_at": now - timedelta(days=90),
                "close_reason": SubscriptionCloseReason.NON_PAYMENT.value,
                "close_note": "Unpaid invoices exceeded 60 days overdue",
            },
        ),
        # 13. Closed (other)
        (
            "DEMO-CLOSED-OTHER",
            "peter@initech.com",
            growth_plan,
            SubscriptionStatus.CLOSED,
            today - timedelta(days=200),
            today + timedelta(days=165),
            {
                "confirmed_at": now - timedelta(days=201),
                "activated_at": now - timedelta(days=200),
                "closed_at": now - timedelta(days=100),
                "close_reason": SubscriptionCloseReason.OTHER.value,
                "close_note": "Consolidated into global enterprise agreement",
            },
        ),
    ]

    for (
        identifier,
        cust_email,
        plan_obj,
        status_val,
        s_date,
        e_date,
        extra_kwargs,
    ) in scenario_notes:
        cust = seeded_customers[cust_email]
        existing = (
            session.execute(
                select(Subscription).where(Subscription.notes.like(f"%[{identifier}]%"))
            )
            .scalars()
            .first()
        )

        if not existing:
            sub_num = subscription_repo.generate_number(session)
            sub = subscription_repo.create(
                session=session,
                number=sub_num,
                customer_id=cust.id,
                plan_id=plan_obj.id,
                start_date=s_date,
                expiry_date=e_date,
                payment_term_id=net30_term.id,
                notes=f"Demo subscription for scenario: {identifier} [{identifier}]",
            )
            sub.status = status_val.value
            for k, v in extra_kwargs.items():
                setattr(sub, k, v)
            session.flush()

            # Lines
            prod_items = [(crm_prod, 1)]
            if analytics_prod:
                prod_items.append((analytics_prod, 1))
            _attach_demo_lines(sub, prod_items)

            # Event
            subscription_repo.create_event(
                session=session,
                subscription_id=sub.id,
                type=SubscriptionEventType.CREATED,
                from_status=None,
                to_status=sub.status,
                actor_user_id=None,
                reason=f"Seeded demo scenario {identifier}",
            )
            cust_label = cust.company_name or cust.name
            print(f"  ✓ Created Subscription {sub.number} ({status_val.value}) for {cust_label}")
        else:
            print(f"  • Existing Subscription {existing.number} ({existing.status})")

    # 14. Renewal Pair: Original (Closed Completed) + Renewal (Draft)
    orig_note = "Demo renewal pair original [DEMO-RENEWAL-ORIG]"
    orig_sub = (
        session.execute(
            select(Subscription).where(Subscription.notes.like("%[DEMO-RENEWAL-ORIG]%"))
        )
        .scalars()
        .first()
    )

    cust_bruce = seeded_customers["bruce@wayne.com"]
    if not orig_sub:
        orig_num = subscription_repo.generate_number(session)
        orig_sub = subscription_repo.create(
            session=session,
            number=orig_num,
            customer_id=cust_bruce.id,
            plan_id=growth_plan.id,
            start_date=today - timedelta(days=365),
            expiry_date=today - timedelta(days=1),
            payment_term_id=net30_term.id,
            notes=orig_note,
        )
        orig_sub.status = SubscriptionStatus.CLOSED.value
        orig_sub.confirmed_at = now - timedelta(days=366)
        orig_sub.activated_at = now - timedelta(days=365)
        orig_sub.closed_at = now - timedelta(days=1)
        orig_sub.close_reason = SubscriptionCloseReason.COMPLETED.value
        session.flush()

        _attach_demo_lines(orig_sub, [(crm_prod, 2)])
        subscription_repo.create_event(
            session=session,
            subscription_id=orig_sub.id,
            type=SubscriptionEventType.STATUS_CHANGED,
            from_status=SubscriptionStatus.ACTIVE.value,
            to_status=SubscriptionStatus.CLOSED.value,
            reason="Completed original period",
        )
        print(f"  ✓ Created Renewal Original {orig_sub.number} (closed completed)")

    renew_sub = (
        session.execute(select(Subscription).where(Subscription.renewal_of_id == orig_sub.id))
        .scalars()
        .first()
    )
    if not renew_sub:
        renew_num = subscription_repo.generate_number(session)
        renew_sub = subscription_repo.create(
            session=session,
            number=renew_num,
            customer_id=cust_bruce.id,
            plan_id=growth_plan.id,
            start_date=orig_sub.expiry_date + timedelta(days=1),
            expiry_date=orig_sub.expiry_date + timedelta(days=366),
            payment_term_id=net30_term.id,
            renewal_of_id=orig_sub.id,
            notes="Renewal contract for Wayne Enterprises [DEMO-RENEWAL-NEW]",
        )
        renew_sub.status = SubscriptionStatus.DRAFT.value
        session.flush()

        _attach_demo_lines(renew_sub, [(crm_prod, 2)])
        subscription_repo.create_event(
            session=session,
            subscription_id=orig_sub.id,
            type=SubscriptionEventType.RENEWED,
            reason=f"Renewed as {renew_sub.number}",
            metadata={
                "renewal_subscription_id": str(renew_sub.id),
                "renewal_number": renew_sub.number,
            },
        )
        subscription_repo.create_event(
            session=session,
            subscription_id=renew_sub.id,
            type=SubscriptionEventType.CREATED,
            reason=f"Created as renewal of {orig_sub.number}",
            metadata={"renewal_of_id": str(orig_sub.id), "renewal_of_number": orig_sub.number},
        )
        print(
            f"  ✓ Created Renewal Subscription {renew_sub.number} "
            f"(draft, renewal of {orig_sub.number})"
        )

    session.commit()
    print("\n--- Demo Data Seeding Complete! ---")


def seed_bulk_data(
    session: Session,
    num_customers: int = 2000,
    num_subscriptions: int = 5000,
    random_seed: int = 42,
    billing_history_months: int = 6,
) -> None:
    """
    Seeds large-scale benchmark data deterministically:
    - num_customers customers inserted in fast batches
    - num_subscriptions subscriptions distributed across statuses and dates with 1-4 lines each
    """
    rng = random.Random(random_seed)
    today = system_clock.today()
    now = system_clock.now()

    print(
        f"\n--- Seeding Bulk Benchmark Data ({num_customers} customers, "
        f"{num_subscriptions} subscriptions, seed={random_seed}) ---"
    )

    # Fetch available plans, products, payment terms
    from sqlalchemy.orm import selectinload

    plans = list(session.execute(select(Plan).where(Plan.is_active)).scalars().all())
    products = list(
        session.execute(
            select(Product).options(selectinload(Product.variants)).where(Product.is_active)
        )
        .scalars()
        .all()
    )
    terms = list(session.execute(select(PaymentTerm).where(PaymentTerm.is_active)).scalars().all())

    if not plans or not products or not terms:
        print("Error: Missing catalog prerequisites. Run seed-catalog first.")
        return

    # Check existing count to be idempotent/append safe
    existing_cust_count = session.execute(select(func.count(Customer.id))).scalar() or 0
    customers_to_create = max(0, num_customers - existing_cust_count)

    customer_ids: list[uuid.UUID] = []
    if existing_cust_count > 0:
        customer_ids = list(session.execute(select(Customer.id)).scalars().all())

    first_names = [
        "Alex",
        "Jordan",
        "Taylor",
        "Morgan",
        "Sam",
        "Chris",
        "Pat",
        "Robin",
        "Casey",
        "Avery",
        "Gokul",
        "Aarav",
        "Priya",
        "Sunita",
        "Rohan",
    ]
    last_names = [
        "Smith",
        "Patel",
        "Sharma",
        "Nair",
        "Iyer",
        "Kumar",
        "Verma",
        "Johnson",
        "Williams",
        "Brown",
        "Jones",
        "Miller",
        "Davis",
    ]
    companies = [
        "Logistics",
        "Cloud Systems",
        "Ventures",
        "Technologies",
        "Analytics",
        "Solutions",
        "Enterprises",
        "Networks",
        "Labs",
        "Digital",
    ]

    batch_size = 500

    if customers_to_create > 0:
        print(f"Inserting {customers_to_create} new customer records in batches of {batch_size}...")
        cust_batch = []
        for i in range(customers_to_create):
            cid = uuid.uuid4()
            customer_ids.append(cid)
            idx = existing_cust_count + i + 1
            fname = rng.choice(first_names)
            lname = rng.choice(last_names)
            comp = f"{lname} {rng.choice(companies)} {idx}"
            email = f"user{idx:05d}_{rng.randint(100, 999)}@example-bulk.com"
            cust_batch.append(
                {
                    "id": cid,
                    "name": f"{fname} {lname}",
                    "company_name": comp,
                    "email": email,
                    "phone": f"+91-98{rng.randint(10000000, 99999999)}",
                    "billing_address": {"city": "Bengaluru", "country": "India"},
                    "tax_id": f"29AAAAA{rng.randint(1000, 9999)}A1Z{rng.randint(1, 9)}",
                    "is_active": True,
                    "created_at": now - timedelta(days=rng.randint(1, 400)),
                    "updated_at": now,
                }
            )
            if len(cust_batch) >= batch_size:
                session.execute(Customer.__table__.insert(), cust_batch)
                session.commit()
                cust_batch = []

        if cust_batch:
            session.execute(Customer.__table__.insert(), cust_batch)
            session.commit()
        print(f"  ✓ {customers_to_create} customers inserted.")

    # 2. Subscriptions
    existing_sub_count = session.execute(select(func.count(Subscription.id))).scalar() or 0
    subs_to_create = max(0, num_subscriptions - existing_sub_count)

    if subs_to_create == 0:
        print(f"Subscriptions already meet target ({existing_sub_count} >= {num_subscriptions}).")
        return

    print(
        f"Inserting {subs_to_create} subscription records with lines in batches of {batch_size}..."
    )

    # Set up sequence / numbering
    is_pg = session.get_bind().dialect.name == "postgresql"
    current_seq = 0
    if is_pg:
        current_seq = (
            session.execute(text("SELECT nextval('subscription_number_seq')")).scalar() or 1
        )

    status_weights = [
        (SubscriptionStatus.DRAFT.value, 0.10),
        (SubscriptionStatus.QUOTATION.value, 0.15),
        (SubscriptionStatus.CONFIRMED.value, 0.15),
        (SubscriptionStatus.ACTIVE.value, 0.45),
        (SubscriptionStatus.CLOSED.value, 0.15),
    ]
    statuses = [s for s, w in status_weights]
    weights = [w for s, w in status_weights]

    sub_batch = []
    lines_batch = []
    events_batch = []

    for _i in range(subs_to_create):
        sub_id = uuid.uuid4()
        current_seq += 1
        sub_number = f"SUB-{current_seq:06d}"
        cust_id = rng.choice(customer_ids)
        chosen_plan = rng.choice(plans)
        chosen_term = rng.choice(terms)
        status = rng.choices(statuses, weights=weights, k=1)[0]

        created_days_ago = rng.randint(5, 360)
        s_date = today - timedelta(days=created_days_ago) + timedelta(days=rng.randint(0, 30))
        e_date = s_date + timedelta(days=365)

        is_paused = False
        paused_at = None
        quotation_date = None
        valid_until = None
        confirmed_at = None
        activated_at = None
        closed_at = None
        close_reason = None

        if status == SubscriptionStatus.QUOTATION.value:
            quotation_date = s_date
            # Some valid, some expired
            if rng.random() < 0.3:
                valid_until = today - timedelta(days=rng.randint(1, 20))
            else:
                valid_until = today + timedelta(days=rng.randint(5, 30))
        elif status == SubscriptionStatus.CONFIRMED.value:
            confirmed_at = now - timedelta(days=rng.randint(1, 10))
            # Start date can be today or in future
            s_date = today + timedelta(days=rng.randint(1, 20))
            e_date = s_date + timedelta(days=365)
        elif status == SubscriptionStatus.ACTIVE.value:
            confirmed_at = now - timedelta(days=created_days_ago + 2)
            activated_at = now - timedelta(days=created_days_ago)
            if rng.random() < 0.1 and chosen_plan.pausable:
                is_paused = True
                paused_at = now - timedelta(days=rng.randint(1, 15))
        elif status == SubscriptionStatus.CLOSED.value:
            confirmed_at = now - timedelta(days=created_days_ago + 2)
            activated_at = now - timedelta(days=created_days_ago)
            closed_at = now - timedelta(days=rng.randint(1, 30))
            close_reason = rng.choice(
                ["completed", "cancelled", "customer_request", "non_payment", "other"]
            )

        # Create 1-4 lines
        num_lines = rng.randint(1, 4)
        selected_prods = rng.sample(products, k=min(num_lines, len(products)))
        subtotal = chosen_plan.price
        for idx, prod in enumerate(selected_prods):
            line_id = uuid.uuid4()
            qty = rng.randint(chosen_plan.min_quantity, chosen_plan.min_quantity + 5)
            u_price = prod.sales_price
            subtotal += u_price * qty
            lines_batch.append(
                {
                    "id": line_id,
                    "subscription_id": sub_id,
                    "product_id": prod.id,
                    "quantity": qty,
                    "unit_price": u_price,
                    "sort_order": idx,
                }
            )

        sub_batch.append(
            {
                "id": sub_id,
                "number": sub_number,
                "customer_id": cust_id,
                "plan_id": chosen_plan.id,
                "template_id": None,
                "renewal_of_id": None,
                "status": status,
                "start_date": s_date,
                "expiry_date": e_date,
                "payment_term_id": chosen_term.id,
                "notes": f"Bulk generated subscription {sub_number}",
                "is_paused": is_paused,
                "paused_at": paused_at,
                "quotation_date": quotation_date,
                "valid_until": valid_until,
                "confirmed_at": confirmed_at,
                "activated_at": activated_at,
                "closed_at": closed_at,
                "close_reason": close_reason,
                "close_note": None,
                "next_billing_date": s_date if status == SubscriptionStatus.ACTIVE.value else None,
                "last_invoiced_through": None,
                "subtotal": subtotal,
                "discount_total": Decimal("0.00"),
                "tax_total": Decimal("0.00"),
                "grand_total": subtotal,
                "created_at": now - timedelta(days=created_days_ago),
                "updated_at": now,
            }
        )

        events_batch.append(
            {
                "id": uuid.uuid4(),
                "subscription_id": sub_id,
                "type": SubscriptionEventType.CREATED.value,
                "from_status": None,
                "to_status": status,
                "actor_user_id": None,
                "reason": "Bulk initial seed",
                "metadata_": {},
                "created_at": now - timedelta(days=created_days_ago),
            }
        )

        if len(sub_batch) >= batch_size:
            session.execute(Subscription.__table__.insert(), sub_batch)
            session.execute(SubscriptionLine.__table__.insert(), lines_batch)
            session.execute(SubscriptionEvent.__table__.insert(), events_batch)
            session.commit()
            sub_batch = []
            lines_batch = []
            events_batch = []

    if sub_batch:
        session.execute(Subscription.__table__.insert(), sub_batch)
        session.execute(SubscriptionLine.__table__.insert(), lines_batch)
        session.execute(SubscriptionEvent.__table__.insert(), events_batch)
        session.commit()

    if is_pg:
        session.execute(text(f"SELECT setval('subscription_number_seq', {current_seq})"))
        session.commit()

    print(f"\n--- Successfully seeded {subs_to_create} bulk subscriptions! ---")

    if billing_history_months > 0:
        print(
            f"\n--- Simulating {billing_history_months} months of billing and payments history ---"
        )
        from app.services.dashboard_service import dashboard_service

        # Query active and confirmed subscriptions to generate billing runs for
        candidate_subs = list(
            session.execute(
                select(
                    Subscription.id,
                    Subscription.customer_id,
                    Subscription.grand_total,
                    Subscription.start_date,
                    Subscription.expiry_date,
                    Subscription.status,
                ).where(
                    Subscription.status.in_(
                        [
                            SubscriptionStatus.ACTIVE.value,
                            SubscriptionStatus.CLOSED.value,
                            SubscriptionStatus.CONFIRMED.value,
                        ]
                    )
                )
            ).all()
        )

        inv_batch = []
        pay_batch = []
        inv_seq = 0
        methods = [
            PaymentMethod.STRIPE.value,
            PaymentMethod.UPI.value,
            PaymentMethod.BANK_TRANSFER.value,
            PaymentMethod.CARD.value,
            PaymentMethod.CASH.value,
            PaymentMethod.CHEQUE.value,
        ]
        method_weights = [0.25, 0.25, 0.25, 0.15, 0.05, 0.05]

        for sub_id, cust_id, total, s_date, _e_date, _sub_status in candidate_subs:
            # Generate 1 to billing_history_months periods
            months_back = min(billing_history_months, max(1, (today - s_date).days // 30))
            for m in range(months_back, 0, -1):
                inv_id = uuid.uuid4()
                inv_seq += 1
                inv_year = (today - timedelta(days=m * 30)).year
                inv_number = f"INV-{inv_year}-{inv_seq:06d}"
                issue_d = today - timedelta(days=m * 30)
                due_d = issue_d + timedelta(days=15)
                p_start = issue_d
                p_end = issue_d + timedelta(days=29)

                # Invoice status outcome roll:
                # 70% paid on time, 15% paid late, 5% partially paid, 8% overdue, 2% cancelled
                roll = rng.random()
                if roll < 0.70:
                    inv_st = InvoiceStatus.PAID.value
                    amt_paid = total
                    amt_due = Decimal("0.00")
                    paid_d = issue_d + timedelta(days=rng.randint(1, 14))
                elif roll < 0.85:
                    inv_st = InvoiceStatus.PAID.value
                    amt_paid = total
                    amt_due = Decimal("0.00")
                    paid_d = due_d + timedelta(days=rng.randint(1, 20))
                elif roll < 0.90:
                    inv_st = InvoiceStatus.CONFIRMED.value
                    amt_paid = (total * Decimal("0.5")).quantize(Decimal("0.01"))
                    amt_due = total - amt_paid
                    paid_d = issue_d + timedelta(days=rng.randint(1, 10))
                elif roll < 0.98:
                    inv_st = InvoiceStatus.CONFIRMED.value
                    amt_paid = Decimal("0.00")
                    amt_due = total
                    paid_d = None
                else:
                    inv_st = InvoiceStatus.CANCELLED.value
                    amt_paid = Decimal("0.00")
                    amt_due = Decimal("0.00")
                    paid_d = None

                inv_batch.append(
                    {
                        "id": inv_id,
                        "number": inv_number,
                        "subscription_id": sub_id,
                        "customer_id": cust_id,
                        "status": inv_st,
                        "issue_date": issue_d,
                        "due_date": due_d,
                        "period_start": p_start,
                        "period_end": p_end,
                        "subtotal": total,
                        "discount_total": Decimal("0.00"),
                        "tax_total": Decimal("0.00"),
                        "grand_total": total,
                        "amount_paid": amt_paid,
                        "amount_due": amt_due,
                        "currency": "INR",
                        "paid_at": now - timedelta(days=(today - paid_d).days) if paid_d else None,
                        "cancelled_at": now - timedelta(days=m * 25)
                        if inv_st == "cancelled"
                        else None,
                        "cancellation_reason": "Customer cancellation"
                        if inv_st == "cancelled"
                        else None,
                        "payment_link_url": None,
                        "billing_run_id": None,
                        "notes": f"Historical billing period {m}",
                        "customer_name": None,
                        "customer_email": None,
                        "customer_tax_id": None,
                        "customer_billing_address": None,
                        "created_at": now - timedelta(days=m * 30),
                        "updated_at": now,
                    }
                )

                if amt_paid > Decimal("0.00") and paid_d:
                    pay_method = rng.choices(methods, weights=method_weights, k=1)[0]
                    pay_batch.append(
                        {
                            "id": uuid.uuid4(),
                            "invoice_id": inv_id,
                            "customer_id": cust_id,
                            "method": pay_method,
                            "amount": amt_paid,
                            "payment_date": paid_d,
                            "reference": f"REF-{rng.randint(100000, 999999)}",
                            "note": f"Historical payment via {pay_method}",
                            "status": PaymentStatus.SUCCEEDED.value,
                            "recorded_by": None,
                            "idempotency_key": None,
                            "stripe_checkout_session_id": f"cs_hist_{rng.randint(100000, 999999)}"
                            if pay_method == "stripe"
                            else None,
                            "stripe_payment_intent_id": None,
                            "stripe_charge_id": None,
                            "voided_at": None,
                            "voided_by": None,
                            "void_reason": None,
                            "created_at": now - timedelta(days=(today - paid_d).days),
                            "updated_at": now,
                        }
                    )

                if len(inv_batch) >= 500:
                    session.execute(Invoice.__table__.insert(), inv_batch)
                    session.execute(Payment.__table__.insert(), pay_batch)
                    session.commit()
                    inv_batch = []
                    pay_batch = []

        if inv_batch:
            session.execute(Invoice.__table__.insert(), inv_batch)
            session.execute(Payment.__table__.insert(), pay_batch)
            session.commit()

        print(f"  ✓ Seeded {inv_seq} historical invoices and payments.")
        print("  ✓ Backfilling daily metrics snapshot table...")
        start_history = today - timedelta(days=billing_history_months * 30)
        days_filled = dashboard_service.backfill_daily_metrics(session, start_history, today)
        print(f"  ✓ Successfully backfilled {days_filled} days of daily metrics.")
