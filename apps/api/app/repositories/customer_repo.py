import uuid
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.pagination import KeysetParams, KeysetResponse, paginate_query
from app.models.customer import Customer


class CustomerRepository:
    def get_by_id(self, session: Session, customer_id: uuid.UUID) -> Customer | None:
        return (
            session.execute(
                select(Customer)
                .options(joinedload(Customer.user))
                .where(Customer.id == customer_id)
            )
            .unique()
            .scalar_one_or_none()
        )

    def get_by_email(
        self, session: Session, email: str, active_only: bool = True
    ) -> Customer | None:
        stmt = select(Customer).where(func.lower(Customer.email) == email.strip().lower())
        if active_only:
            stmt = stmt.where(Customer.is_active.is_(True))
        return session.execute(stmt).scalars().first()

    def get_by_user_id(self, session: Session, user_id: uuid.UUID) -> Customer | None:
        return (
            session.execute(select(Customer).where(Customer.user_id == user_id)).scalars().first()
        )

    def list_customers(
        self,
        session: Session,
        params: KeysetParams,
        is_active: bool | None = None,
        has_portal_login: bool | None = None,
        q: str | None = None,
    ) -> KeysetResponse[Customer]:
        query = select(Customer)

        if is_active is not None:
            query = query.where(Customer.is_active == is_active)

        if has_portal_login is True:
            query = query.where(Customer.user_id.isnot(None))
        elif has_portal_login is False:
            query = query.where(Customer.user_id.is_(None))

        if q and q.strip():
            term = f"%{q.strip()}%"
            query = query.where(
                or_(
                    Customer.name.ilike(term),
                    Customer.company_name.ilike(term),
                    Customer.email.ilike(term),
                    Customer.phone.ilike(term),
                )
            )

        return paginate_query(
            session=session,
            query=query,
            model=Customer,
            params=params,
            default_sort_field="created_at",
            default_sort_direction="desc",
        )

    def create(
        self,
        session: Session,
        name: str,
        email: str,
        company_name: str | None = None,
        phone: str | None = None,
        billing_address: dict[str, Any] | None = None,
        tax_id: str | None = None,
        notes: str | None = None,
        user_id: uuid.UUID | None = None,
        created_by: uuid.UUID | None = None,
    ) -> Customer:
        customer = Customer(
            name=name.strip(),
            email=email.strip().lower(),
            company_name=company_name.strip() if company_name else None,
            phone=phone.strip() if phone else None,
            billing_address=billing_address or {},
            tax_id=tax_id.strip() if tax_id else None,
            notes=notes.strip() if notes else None,
            user_id=user_id,
            created_by=created_by,
            is_active=True,
        )
        session.add(customer)
        session.flush()
        return customer

    def update(
        self,
        session: Session,
        customer: Customer,
        name: str | None = None,
        email: str | None = None,
        company_name: str | None = None,
        phone: str | None = None,
        billing_address: dict[str, Any] | None = None,
        tax_id: str | None = None,
        notes: str | None = None,
        user_id: uuid.UUID | None = None,
        is_active: bool | None = None,
    ) -> Customer:
        if name is not None:
            customer.name = name.strip()
        if email is not None:
            customer.email = email.strip().lower()
        if company_name is not None:
            customer.company_name = company_name.strip() if company_name else None
        if phone is not None:
            customer.phone = phone.strip() if phone else None
        if billing_address is not None:
            customer.billing_address = billing_address
        if tax_id is not None:
            customer.tax_id = tax_id.strip() if tax_id else None
        if notes is not None:
            customer.notes = notes.strip() if notes else None
        if user_id is not None:
            customer.user_id = user_id
        if is_active is not None:
            customer.is_active = is_active

        session.add(customer)
        session.flush()
        return customer

    def archive(self, session: Session, customer: Customer) -> Customer:
        customer.is_active = False
        session.add(customer)
        session.flush()
        return customer

    def restore(self, session: Session, customer: Customer) -> Customer:
        customer.is_active = True
        session.add(customer)
        session.flush()
        return customer


customer_repo = CustomerRepository()
