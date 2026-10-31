"""
Authentication service orchestrating registration, credential validation,
session lifecycle (JWT & refresh token rotation with reuse detection),
password resets, email verification, and staff invitation acceptance.
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.errors import (
    AccountLockedError,
    AuthenticationError,
    ConflictError,
    NotFoundError,
    RateLimitExceededError,
    TokenExpiredError,
    TokenInvalidError,
    ValidationError,
)
from app.core.logging import logger
from app.core.rate_limit import rate_limiter
from app.core.security import (
    create_access_token,
    ensure_utc,
    generate_secure_token,
    hash_password,
    hash_token,
    needs_rehash,
    validate_password_policy,
    verify_password,
)
from app.models.user import User, UserRole
from app.repositories import audit_repo, customer_repo, invitation_repo, token_repo, user_repo
from app.services.email.email_service import email_service


def mask_email(email: str) -> str:
    """Mask email address for public verification pages (e.g. a***x@domain.com)."""
    parts = email.strip().split("@")
    if len(parts) != 2:
        return email
    local, domain = parts
    masked_local = local[0] + "***" if len(local) <= 2 else local[0] + "***" + local[-1]
    return f"{masked_local}@{domain}"


class AuthService:
    def __init__(self) -> None:
        self.user_repo = user_repo
        self.customer_repo = customer_repo
        self.token_repo = token_repo
        self.invitation_repo = invitation_repo
        self.audit_repo = audit_repo
        self.email_service = email_service
        self.rate_limiter = rate_limiter

    # --------------------------------------------------------------------------
    # Registration
    # --------------------------------------------------------------------------

    def register_customer(
        self,
        session: Session,
        email: str,
        password: str,
        full_name: str,
        company_name: str | None = None,
        phone: str | None = None,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> tuple[User, str, str]:
        """
        Public sign-up endpoint. Strictly creates CUSTOMER accounts only.
        Returns (user, access_token, raw_refresh_token).
        """
        # Rate limit registration per IP
        if ip:
            res = self.rate_limiter.check_rate_limit(f"ratelimit:register:ip:{ip}", 10, 60)
            if not res.allowed:
                raise RateLimitExceededError()

        # Validate password policy
        unmet_rules = validate_password_policy(password)
        if unmet_rules:
            raise ValidationError(
                message="Password does not satisfy policy requirements",
                details=unmet_rules,
            )

        # Check case-insensitive uniqueness
        normalized_email = email.strip().lower()
        if self.user_repo.get_by_email(session, normalized_email):
            raise ConflictError("An account with this email address already exists")

        # Hash password using Argon2id
        hashed_password = hash_password(password)

        # Create user (role=CUSTOMER) and customer profile
        user = self.user_repo.create_user(
            session=session,
            email=normalized_email,
            password_hash=hashed_password,
            full_name=full_name,
            role=UserRole.CUSTOMER,
            is_active=True,
            email_verified_at=None,
        )

        existing_customer = self.customer_repo.get_by_email(
            session, normalized_email, active_only=True
        )
        if not existing_customer:
            # Self-registration with no match creates a new customer record, as today
            self.customer_repo.create(
                session=session,
                name=full_name,
                email=normalized_email,
                company_name=company_name,
                phone=phone,
                user_id=user.id,
            )

        # Create email verification token (valid 24h)
        raw_verify_token = generate_secure_token()
        verify_token_hash = hash_token(raw_verify_token)
        verify_expires = datetime.now(UTC) + timedelta(hours=24)
        self.token_repo.create_email_verification_token(
            session=session,
            user_id=user.id,
            token_hash=verify_token_hash,
            expires_at=verify_expires,
        )

        # Enqueue verification & welcome emails
        self.email_service.enqueue(
            session=session,
            to_email=user.email,
            template="verify_email",
            subject="Verify your Brightloop email address",
            context={
                "name": user.full_name,
                "email": user.email,
                "token": raw_verify_token,
            },
        )
        self.email_service.enqueue(
            session=session,
            to_email=user.email,
            template="welcome",
            subject="Welcome to Brightloop",
            context={
                "name": user.full_name,
                "email": user.email,
            },
        )

        # Create session tokens (login on register)
        raw_refresh_token = generate_secure_token()
        refresh_token_hash = hash_token(raw_refresh_token)
        family_id = uuid.uuid4()
        refresh_expires = datetime.now(UTC) + timedelta(days=14)

        self.token_repo.create_refresh_token(
            session=session,
            user_id=user.id,
            family_id=family_id,
            token_hash=refresh_token_hash,
            expires_at=refresh_expires,
            user_agent=user_agent,
            ip=ip,
        )

        access_token = create_access_token(user.id, user.role.value)

        # Audit log
        self.audit_repo.record(
            session=session,
            actor_user_id=user.id,
            action="register",
            entity_type="user",
            entity_id=str(user.id),
            ip=ip,
            metadata={"role": user.role.value},
        )
        self.audit_repo.record(
            session=session,
            actor_user_id=user.id,
            action="login_success",
            entity_type="session",
            entity_id=str(family_id),
            ip=ip,
            metadata={"source": "registration"},
        )

        return user, access_token, raw_refresh_token

    # --------------------------------------------------------------------------
    # Login
    # --------------------------------------------------------------------------

    def login(
        self,
        session: Session,
        email: str,
        password: str,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> tuple[User, str, str]:
        """
        Authenticate user. Enforces lockout after 5 consecutive failures,
        argon2id rehash if parameters changed, and identical generic error parity.
        """
        normalized_email = email.strip().lower()

        # Rate limit per IP and per email
        if ip:
            res_ip = self.rate_limiter.check_rate_limit(f"ratelimit:login:ip:{ip}", 20, 60)
            if not res_ip.allowed:
                raise RateLimitExceededError()
        res_email = self.rate_limiter.check_rate_limit(
            f"ratelimit:login:email:{normalized_email}", 10, 60
        )
        if not res_email.allowed:
            raise RateLimitExceededError()

        user = self.user_repo.get_by_email(session, normalized_email)

        # Parity: If user not found, perform dummy verification to avoid timing side-channels
        if not user:
            # Dummy verify against fixed argon2 hash
            verify_password("dummy-password", "$argon2id$v=19$m=65536,t=2,p=1$c29tZXNhbHQ$dummy")
            raise AuthenticationError("Invalid email or password")

        # Check account activation
        if not user.is_active:
            raise AuthenticationError("Account is deactivated. Please contact support.")

        # Check lockout
        now = datetime.now(UTC)
        if user.locked_until and ensure_utc(user.locked_until) > now:
            self.audit_repo.record(
                session=session,
                actor_user_id=user.id,
                action="login_locked",
                entity_type="user",
                entity_id=str(user.id),
                ip=ip,
            )
            # Spec: do not reveal lockout details beyond a generic "try again later"
            raise AccountLockedError()

        # Verify password
        if not verify_password(password, user.password_hash):
            count, locked_until = self.user_repo.record_login_failure(session, user)
            self.audit_repo.record(
                session=session,
                actor_user_id=user.id,
                action="login_failure",
                entity_type="user",
                entity_id=str(user.id),
                ip=ip,
                metadata={"failed_count": count, "locked": locked_until is not None},
            )
            if locked_until is not None:
                raise AccountLockedError()
            raise AuthenticationError("Invalid email or password")

        # Check if hash needs upgrade
        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        # Reset failed logins & update last login
        self.user_repo.update_last_login(session, user)

        # Issue tokens
        raw_refresh_token = generate_secure_token()
        refresh_token_hash = hash_token(raw_refresh_token)
        family_id = uuid.uuid4()
        refresh_expires = datetime.now(UTC) + timedelta(days=14)

        self.token_repo.create_refresh_token(
            session=session,
            user_id=user.id,
            family_id=family_id,
            token_hash=refresh_token_hash,
            expires_at=refresh_expires,
            user_agent=user_agent,
            ip=ip,
        )

        access_token = create_access_token(user.id, user.role.value)

        self.audit_repo.record(
            session=session,
            actor_user_id=user.id,
            action="login_success",
            entity_type="session",
            entity_id=str(family_id),
            ip=ip,
        )

        return user, access_token, raw_refresh_token

    # --------------------------------------------------------------------------
    # Refresh Token Rotation with Reuse Detection
    # --------------------------------------------------------------------------

    def refresh(
        self,
        session: Session,
        raw_refresh_token: str,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> tuple[User, str, str]:
        """
        Rotates refresh token. If a previously-revoked token is presented,
        reuse detection triggers and revokes the entire family immediately.
        """
        token_hash = hash_token(raw_refresh_token)
        token_record = self.token_repo.get_refresh_token_by_hash(session, token_hash)

        if not token_record:
            raise TokenInvalidError("Invalid refresh token")

        # Check if already revoked -> REUSE DETECTED!
        if token_record.revoked_at is not None:
            logger.warning(
                f"Refresh token reuse detected for family {token_record.family_id}. "
                "Revoking entire family."
            )
            self.token_repo.revoke_family(session, token_record.family_id)
            self.audit_repo.record(
                session=session,
                actor_user_id=token_record.user_id,
                action="refresh_token_reuse_detected",
                entity_type="refresh_family",
                entity_id=str(token_record.family_id),
                ip=ip,
            )
            raise AuthenticationError("Session expired or compromised. Please log in again.")

        now = datetime.now(UTC)
        if ensure_utc(token_record.expires_at) <= now:
            raise TokenExpiredError("Refresh token has expired. Please log in again.")

        user = self.user_repo.get_by_id(session, token_record.user_id)
        if not user or not user.is_active:
            raise AuthenticationError("Account is inactive or not found")

        # Rotate token
        new_raw_refresh = generate_secure_token()
        new_token_hash = hash_token(new_raw_refresh)
        new_expires = now + timedelta(days=14)

        self.token_repo.rotate_refresh_token(
            session=session,
            old_token=token_record,
            new_token_hash=new_token_hash,
            new_expires_at=new_expires,
            user_agent=user_agent,
            ip=ip,
        )

        new_access_token = create_access_token(user.id, user.role.value)

        return user, new_access_token, new_raw_refresh

    # --------------------------------------------------------------------------
    # Logout
    # --------------------------------------------------------------------------

    def logout(
        self,
        session: Session,
        raw_refresh_token: str | None,
        actor_user_id: uuid.UUID | None = None,
        ip: str | None = None,
    ) -> None:
        if raw_refresh_token:
            token_hash = hash_token(raw_refresh_token)
            token = self.token_repo.get_refresh_token_by_hash(session, token_hash)
            if token and token.revoked_at is None:
                token.revoked_at = datetime.now(UTC)
                session.add(token)

        self.audit_repo.record(
            session=session,
            actor_user_id=actor_user_id,
            action="logout",
            entity_type="session",
            entity_id=str(actor_user_id) if actor_user_id else None,
            ip=ip,
        )

    def logout_all(
        self,
        session: Session,
        user_id: uuid.UUID,
        ip: str | None = None,
    ) -> None:
        """Revoke all refresh token families for the user across all devices."""
        revoked_count = self.token_repo.revoke_all_user_families(session, user_id)
        self.audit_repo.record(
            session=session,
            actor_user_id=user_id,
            action="logout_all",
            entity_type="user",
            entity_id=str(user_id),
            ip=ip,
            metadata={"revoked_count": revoked_count},
        )

    # --------------------------------------------------------------------------
    # Password Reset
    # --------------------------------------------------------------------------

    def forgot_password(
        self,
        session: Session,
        email: str,
        ip: str | None = None,
    ) -> None:
        """
        Initiates password reset flow.
        CRITICAL: Never reveal whether the email exists (constant response).
        """
        normalized_email = email.strip().lower()

        # Rate limiting
        if ip:
            res_ip = self.rate_limiter.check_rate_limit(f"ratelimit:forgot:ip:{ip}", 10, 60)
            if not res_ip.allowed:
                raise RateLimitExceededError()
        res_email = self.rate_limiter.check_rate_limit(
            f"ratelimit:forgot:email:{normalized_email}", 5, 60
        )
        if not res_email.allowed:
            raise RateLimitExceededError()

        user = self.user_repo.get_by_email(session, normalized_email)
        if user and user.is_active:
            raw_token = generate_secure_token()
            token_hash = hash_token(raw_token)
            expires_at = datetime.now(UTC) + timedelta(minutes=30)

            self.token_repo.create_password_reset_token(
                session=session,
                user_id=user.id,
                token_hash=token_hash,
                expires_at=expires_at,
            )

            self.email_service.enqueue(
                session=session,
                to_email=user.email,
                template="password_reset",
                subject="Reset your Brightloop password",
                context={
                    "name": user.full_name,
                    "email": user.email,
                    "token": raw_token,
                },
            )

            self.audit_repo.record(
                session=session,
                actor_user_id=user.id,
                action="password_reset_requested",
                entity_type="user",
                entity_id=str(user.id),
                ip=ip,
            )

    def reset_password(
        self,
        session: Session,
        raw_token: str,
        new_password: str,
        ip: str | None = None,
    ) -> User:
        """
        Completes password reset: single use, 30 min expiry, revokes ALL sessions,
        and sends 'password changed' security notice email.
        """
        unmet_rules = validate_password_policy(new_password)
        if unmet_rules:
            raise ValidationError(
                message="Password does not satisfy policy requirements",
                details=unmet_rules,
            )

        token_hash = hash_token(raw_token)
        token_record = self.token_repo.get_password_reset_token_by_hash(session, token_hash)

        now = datetime.now(UTC)
        if (
            not token_record
            or token_record.used_at is not None
            or ensure_utc(token_record.expires_at) <= now
        ):
            raise TokenInvalidError("Password reset link is invalid or has expired")

        user = self.user_repo.get_by_id(session, token_record.user_id)
        if not user or not user.is_active:
            raise AuthenticationError("Account not found or inactive")

        # Mark token as used
        self.token_repo.mark_password_reset_token_used(session, token_record)

        # Update password
        new_hash = hash_password(new_password)
        self.user_repo.update_password(session, user, new_hash)

        # Revoke ALL active refresh token families for user
        self.token_repo.revoke_all_user_families(session, user.id)

        # Enqueue "password changed" security notification email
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
            action="password_reset_completed",
            entity_type="user",
            entity_id=str(user.id),
            ip=ip,
        )

        return user

    # --------------------------------------------------------------------------
    # Email Verification
    # --------------------------------------------------------------------------

    def verify_email(
        self,
        session: Session,
        raw_token: str,
        ip: str | None = None,
    ) -> User:
        token_hash = hash_token(raw_token)
        token_record = self.token_repo.get_email_verification_token_by_hash(session, token_hash)

        now = datetime.now(UTC)
        if (
            not token_record
            or token_record.used_at is not None
            or ensure_utc(token_record.expires_at) <= now
        ):
            raise TokenInvalidError("Verification link is invalid or has expired")

        user = self.user_repo.get_by_id(session, token_record.user_id)
        if not user:
            raise NotFoundError("User not found")

        self.token_repo.mark_email_verification_token_used(session, token_record)
        self.user_repo.set_email_verified(session, user)

        # Portal linking rule (b): Link unlinked customer matching email upon email verification
        if not user.customer:
            existing_customer = self.customer_repo.get_by_email(
                session, user.email, active_only=True
            )
            if existing_customer and existing_customer.user_id is None:
                existing_customer.user_id = user.id
                session.add(existing_customer)
            elif not existing_customer:
                self.customer_repo.create(
                    session=session,
                    name=user.full_name,
                    email=user.email,
                    user_id=user.id,
                )

        self.audit_repo.record(
            session=session,
            actor_user_id=user.id,
            action="email_verified",
            entity_type="user",
            entity_id=str(user.id),
            ip=ip,
        )

        return user

    def resend_verification(
        self,
        session: Session,
        user: User,
        ip: str | None = None,
    ) -> None:
        """No user enumeration: always returns 202."""
        if ip:
            res_ip = self.rate_limiter.check_rate_limit(f"ratelimit:resend_ver:ip:{ip}", 5, 60)
            if not res_ip.allowed:
                raise RateLimitExceededError()

        if user.email_verified_at is not None:
            return

        raw_token = generate_secure_token()
        token_hash = hash_token(raw_token)
        expires_at = datetime.now(UTC) + timedelta(hours=24)

        self.token_repo.create_email_verification_token(
            session=session,
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        self.email_service.enqueue(
            session=session,
            to_email=user.email,
            template="verify_email",
            subject="Verify your Brightloop email address",
            context={
                "name": user.full_name,
                "email": user.email,
                "token": raw_token,
            },
        )

    # --------------------------------------------------------------------------
    # Staff Invitation Acceptance
    # --------------------------------------------------------------------------

    def validate_invite_token(
        self,
        session: Session,
        raw_token: str,
    ) -> dict[str, str]:
        """Validates token and returns masked email and role for accept page."""
        token_hash = hash_token(raw_token)
        invite = self.invitation_repo.get_by_hash(session, token_hash)

        now = datetime.now(UTC)
        if (
            not invite
            or invite.accepted_at is not None
            or invite.revoked_at is not None
            or ensure_utc(invite.expires_at) <= now
        ):
            raise TokenInvalidError("Invitation link is invalid, expired, or has already been used")

        role_str = invite.role.value if hasattr(invite.role, "value") else str(invite.role)
        return {
            "email": mask_email(invite.email),
            "role": role_str,
            "full_name": invite.full_name or "",
        }

    def accept_invite(
        self,
        session: Session,
        raw_token: str,
        full_name: str,
        password: str,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> tuple[User, str, str]:
        """
        Accepts invitation: creates staff user, logs in, marks invite accepted.
        """
        if ip:
            res_ip = self.rate_limiter.check_rate_limit(f"ratelimit:accept_invite:ip:{ip}", 10, 60)
            if not res_ip.allowed:
                raise RateLimitExceededError()

        unmet_rules = validate_password_policy(password)
        if unmet_rules:
            raise ValidationError(
                message="Password does not satisfy policy requirements",
                details=unmet_rules,
            )

        token_hash = hash_token(raw_token)
        invite = self.invitation_repo.get_by_hash(session, token_hash)

        now = datetime.now(UTC)
        if (
            not invite
            or invite.accepted_at is not None
            or invite.revoked_at is not None
            or ensure_utc(invite.expires_at) <= now
        ):
            raise TokenInvalidError("Invitation is invalid, expired, or has already been accepted")

        # Verify no account exists with this email
        if self.user_repo.get_by_email(session, invite.email):
            raise ConflictError("An account with this email address already exists")

        hashed_password = hash_password(password)
        role_enum = UserRole(invite.role) if isinstance(invite.role, str) else invite.role
        user = self.user_repo.create_user(
            session=session,
            email=invite.email,
            password_hash=hashed_password,
            full_name=full_name.strip(),
            role=role_enum,
            is_active=True,
            email_verified_at=now,
        )

        self.invitation_repo.mark_accepted(session, invite)

        # Portal linking rule (a): Link customer record when staff sends a
        # portal invitation and invitee accepts it
        if invite.customer_id:
            customer = self.customer_repo.get_by_id(session, invite.customer_id)
            if customer:
                customer.user_id = user.id
                session.add(customer)
        elif str(invite.role).lower() == UserRole.CUSTOMER.value:
            customer = self.customer_repo.get_by_email(session, invite.email, active_only=True)
            if customer:
                customer.user_id = user.id
                session.add(customer)

        # Issue session tokens
        raw_refresh = generate_secure_token()
        refresh_hash = hash_token(raw_refresh)
        family_id = uuid.uuid4()
        refresh_expires = now + timedelta(days=14)

        self.token_repo.create_refresh_token(
            session=session,
            user_id=user.id,
            family_id=family_id,
            token_hash=refresh_hash,
            expires_at=refresh_expires,
            user_agent=user_agent,
            ip=ip,
        )

        access_token = create_access_token(user.id, user.role.value)

        self.audit_repo.record(
            session=session,
            actor_user_id=user.id,
            action="invite_accepted",
            entity_type="invitation",
            entity_id=str(invite.id),
            ip=ip,
        )
        self.audit_repo.record(
            session=session,
            actor_user_id=user.id,
            action="login_success",
            entity_type="session",
            entity_id=str(family_id),
            ip=ip,
            metadata={"source": "invitation"},
        )

        return user, access_token, raw_refresh


auth_service = AuthService()
