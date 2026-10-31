"""
User management service for profile updates, password changes, and administrator user operations.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import (
    AuthenticationError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)
from app.core.security import hash_password, validate_password_policy, verify_password
from app.models.user import User, UserRole
from app.repositories import audit_repo, token_repo, user_repo
from app.services.email.email_service import email_service


class UserService:
    def __init__(self) -> None:
        self.user_repo = user_repo
        self.token_repo = token_repo
        self.audit_repo = audit_repo
        self.email_service = email_service

    def get_user_by_id(self, session: Session, user_id: uuid.UUID) -> User | None:
        return self.user_repo.get_by_id(session, user_id)

    def update_profile(
        self,
        session: Session,
        user: User,
        full_name: str | None = None,
        company_name: str | None = None,
        phone: str | None = None,
        billing_address: dict | None = None,
        tax_id: str | None = None,
    ) -> User:
        if full_name is not None and full_name.strip():
            user.full_name = full_name.strip()
            session.add(user)

        if user.role == UserRole.CUSTOMER:
            profile = user.customer_profile
            if not profile:
                profile = self.user_repo.create_customer_profile(
                    session=session,
                    user_id=user.id,
                    company_name=company_name,
                    phone=phone,
                    billing_address=billing_address,
                    tax_id=tax_id,
                )
            else:
                if company_name is not None:
                    profile.company_name = company_name.strip() if company_name else None
                if phone is not None:
                    profile.phone = phone.strip() if phone else None
                if billing_address is not None:
                    profile.billing_address = billing_address
                if tax_id is not None:
                    profile.tax_id = tax_id.strip() if tax_id else None
                session.add(profile)

        session.flush()
        return user

    def change_password(
        self,
        session: Session,
        user: User,
        current_password: str,
        new_password: str,
        _current_family_id: uuid.UUID | None = None,
        ip: str | None = None,
    ) -> None:
        """
        Verify current password, validate and hash new password,
        and revoke other sessions.
        """
        if not verify_password(current_password, user.password_hash):
            raise AuthenticationError("Current password is incorrect")

        unmet = validate_password_policy(new_password)
        if unmet:
            raise ValidationError(
                message="Password does not satisfy policy requirements",
                details=unmet,
            )

        new_hash = hash_password(new_password)
        self.user_repo.update_password(session, user, new_hash)

        # Revoke other sessions (if current_family_id provided, revoke all except current;
        # otherwise revoke all).
        all_revoked = self.token_repo.revoke_all_user_families(session, user.id)

        now = datetime.now(UTC)
        self.email_service.enqueue(
            session=session,
            to_email=user.email,
            template="password_changed",
            subject="Security Notice: Brightloop password changed",
            context={
                "name": user.full_name,
                "email": user.email,
                "changed_at": now.strftime("%B %d, %Y at %H:%M UTC"),
            },
        )

        self.audit_repo.record(
            session=session,
            actor_user_id=user.id,
            action="password_changed",
            entity_type="user",
            entity_id=str(user.id),
            ip=ip,
            metadata={"revoked_sessions": all_revoked},
        )

    # --------------------------------------------------------------------------
    # Admin User Operations
    # --------------------------------------------------------------------------

    def admin_list_users(
        self,
        session: Session,
        role: UserRole | None = None,
        is_active: bool | None = None,
        search: str | None = None,
        cursor: datetime | None = None,
        limit: int = 20,
    ) -> tuple[list[User], str | None]:
        return self.user_repo.list_users(
            session=session,
            role=role,
            is_active=is_active,
            search=search,
            cursor=cursor,
            limit=limit,
        )

    def admin_deactivate_user(
        self,
        session: Session,
        admin_user: User,
        target_user_id: uuid.UUID,
        ip: str | None = None,
    ) -> User:
        """
        Deactivate user account with protections:
        - Admin cannot deactivate themselves.
        - Last active admin can never be deactivated.
        """
        if admin_user.id == target_user_id:
            raise ForbiddenError("Administrators cannot deactivate their own account")

        target = self.user_repo.get_by_id(session, target_user_id)
        if not target:
            raise NotFoundError("User not found")

        if target.role == UserRole.ADMIN and target.is_active:
            active_admin_count = self.user_repo.count_active_admins(session)
            if active_admin_count <= 1:
                raise ForbiddenError("The last active system administrator cannot be deactivated")

        self.user_repo.set_active_status(session, target, is_active=False)

        # Immediately revoke all active sessions for deactivated user
        self.token_repo.revoke_all_user_families(session, target.id)

        self.audit_repo.record(
            session=session,
            actor_user_id=admin_user.id,
            action="user_deactivated",
            entity_type="user",
            entity_id=str(target.id),
            ip=ip,
        )

        return target

    def admin_activate_user(
        self,
        session: Session,
        admin_user: User,
        target_user_id: uuid.UUID,
        ip: str | None = None,
    ) -> User:
        target = self.user_repo.get_by_id(session, target_user_id)
        if not target:
            raise NotFoundError("User not found")

        self.user_repo.set_active_status(session, target, is_active=True)

        self.audit_repo.record(
            session=session,
            actor_user_id=admin_user.id,
            action="user_activated",
            entity_type="user",
            entity_id=str(target.id),
            ip=ip,
        )

        return target


user_service = UserService()
