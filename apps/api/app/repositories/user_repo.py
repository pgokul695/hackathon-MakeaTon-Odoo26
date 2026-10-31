"""
User repository for data access operations on User and CustomerProfile models.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.models.customer import Customer
from app.models.user import User, UserRole


class UserRepository:
    def get_by_id(self, session: Session, user_id: uuid.UUID) -> User | None:
        return (
            session.execute(
                select(User).options(joinedload(User.customer)).where(User.id == user_id)
            )
            .unique()
            .scalar_one_or_none()
        )

    def get_by_email(self, session: Session, email: str) -> User | None:
        normalized = email.strip().lower()
        return (
            session.execute(
                select(User)
                .options(joinedload(User.customer))
                .where(func.lower(User.email) == normalized)
            )
            .unique()
            .scalar_one_or_none()
        )

    def create_user(
        self,
        session: Session,
        email: str,
        password_hash: str,
        full_name: str,
        role: UserRole,
        is_active: bool = True,
        email_verified_at: datetime | None = None,
    ) -> User:
        user = User(
            email=email.strip().lower(),
            password_hash=password_hash,
            full_name=full_name.strip(),
            role=role,
            is_active=is_active,
            email_verified_at=email_verified_at,
        )
        session.add(user)
        session.flush()
        return user

    def create_customer_profile(
        self,
        session: Session,
        user_id: uuid.UUID,
        name: str | None = None,
        email: str | None = None,
        company_name: str | None = None,
        phone: str | None = None,
        billing_address: dict | None = None,
        tax_id: str | None = None,
    ) -> Customer:
        user = session.get(User, user_id)
        cust_name = name or (user.full_name if user else "Customer")
        cust_email = email or (user.email if user else "")
        customer = Customer(
            user_id=user_id,
            name=cust_name,
            email=cust_email.lower(),
            company_name=company_name.strip() if company_name else None,
            phone=phone.strip() if phone else None,
            billing_address=billing_address or {},
            tax_id=tax_id.strip() if tax_id else None,
            is_active=True,
        )
        session.add(customer)
        session.flush()
        return customer

    def update_last_login(self, session: Session, user: User) -> None:
        user.last_login_at = datetime.now(UTC)
        user.failed_login_count = 0
        user.locked_until = None
        session.add(user)

    def record_login_failure(
        self,
        session: Session,
        user: User,
        max_failures: int = 5,
        lock_minutes: int = 15,
    ) -> tuple[int, datetime | None]:
        """
        Increment failed login count. If it reaches max_failures, lock account for lock_minutes.
        Returns (new_failed_count, locked_until).
        """
        now = datetime.now(UTC)
        user.failed_login_count += 1
        if user.failed_login_count >= max_failures:
            user.locked_until = now + timedelta(minutes=lock_minutes)
        session.add(user)
        session.flush()
        return user.failed_login_count, user.locked_until

    def reset_login_failures(self, session: Session, user: User) -> None:
        user.failed_login_count = 0
        user.locked_until = None
        session.add(user)

    def update_password(self, session: Session, user: User, password_hash: str) -> None:
        user.password_hash = password_hash
        user.failed_login_count = 0
        user.locked_until = None
        session.add(user)

    def set_email_verified(self, session: Session, user: User) -> None:
        user.email_verified_at = datetime.now(UTC)
        session.add(user)

    def set_active_status(self, session: Session, user: User, is_active: bool) -> None:
        user.is_active = is_active
        session.add(user)

    def count_active_admins(self, session: Session) -> int:
        return (
            session.scalar(
                select(func.count(User.id)).where(
                    User.role == UserRole.ADMIN,
                    User.is_active.is_(True),
                )
            )
            or 0
        )

    def list_users(
        self,
        session: Session,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        cursor: datetime | None = None,
        limit: int = 20,
    ) -> tuple[list[User], str | None]:
        """
        Keyset pagination ordered by (created_at DESC, id DESC).
        Returns (users, next_cursor_iso).
        """
        stmt = (
            select(User)
            .options(joinedload(User.customer))
            .order_by(User.created_at.desc(), User.id.desc())
        )

        if role:
            stmt = stmt.where(User.role == role)
        if is_active is not None:
            stmt = stmt.where(User.is_active == is_active)
        if search:
            q = f"%{search.strip().lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(User.email).like(q),
                    func.lower(User.full_name).like(q),
                )
            )

        if cursor:
            stmt = stmt.where(User.created_at < cursor)

        # Fetch limit + 1 to determine if there's a next page
        stmt = stmt.limit(limit + 1)
        results = list(session.execute(stmt).unique().scalars().all())

        next_cursor = None
        if len(results) > limit:
            results = results[:limit]
            next_cursor = results[-1].created_at.isoformat()

        return results, next_cursor


user_repo = UserRepository()
