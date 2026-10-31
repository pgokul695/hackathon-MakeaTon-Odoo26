"""
Token repository for RefreshToken, PasswordResetToken, and EmailVerificationToken models.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.token import EmailVerificationToken, PasswordResetToken, RefreshToken


class TokenRepository:
    # --------------------------------------------------------------------------
    # Refresh Tokens
    # --------------------------------------------------------------------------

    def create_refresh_token(
        self,
        session: Session,
        user_id: uuid.UUID,
        family_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> RefreshToken:
        token = RefreshToken(
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            expires_at=expires_at,
            user_agent=user_agent,
            ip=ip,
        )
        session.add(token)
        session.flush()
        return token

    def get_refresh_token_by_hash(
        self,
        session: Session,
        token_hash: str,
    ) -> RefreshToken | None:
        return session.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()

    def rotate_refresh_token(
        self,
        session: Session,
        old_token: RefreshToken,
        new_token_hash: str,
        new_expires_at: datetime,
        user_agent: str | None = None,
        ip: str | None = None,
    ) -> RefreshToken:
        """
        Creates new token in same family and atomically links old_token -> new_token.
        """
        now = datetime.now(UTC)
        new_token = RefreshToken(
            user_id=old_token.user_id,
            family_id=old_token.family_id,
            token_hash=new_token_hash,
            expires_at=new_expires_at,
            user_agent=user_agent,
            ip=ip,
        )
        session.add(new_token)
        session.flush()

        old_token.revoked_at = now
        old_token.replaced_by_id = new_token.id
        session.add(old_token)
        session.flush()
        return new_token

    def revoke_family(self, session: Session, family_id: uuid.UUID) -> int:
        """Revoke all refresh tokens in a given family (e.g. upon detected reuse)."""
        now = datetime.now(UTC)
        result = session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        session.flush()
        return result.rowcount

    def revoke_all_user_families(self, session: Session, user_id: uuid.UUID) -> int:
        """Revoke all refresh tokens for a user (e.g. on password reset or logout-all)."""
        now = datetime.now(UTC)
        result = session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        session.flush()
        return result.rowcount

    # --------------------------------------------------------------------------
    # Password Reset Tokens
    # --------------------------------------------------------------------------

    def create_password_reset_token(
        self,
        session: Session,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> PasswordResetToken:
        token = PasswordResetToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        session.add(token)
        session.flush()
        return token

    def get_password_reset_token_by_hash(
        self,
        session: Session,
        token_hash: str,
    ) -> PasswordResetToken | None:
        return session.execute(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        ).scalar_one_or_none()

    def mark_password_reset_token_used(
        self,
        session: Session,
        token: PasswordResetToken,
    ) -> None:
        token.used_at = datetime.now(UTC)
        session.add(token)
        session.flush()

    # --------------------------------------------------------------------------
    # Email Verification Tokens
    # --------------------------------------------------------------------------

    def create_email_verification_token(
        self,
        session: Session,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> EmailVerificationToken:
        token = EmailVerificationToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        session.add(token)
        session.flush()
        return token

    def get_email_verification_token_by_hash(
        self,
        session: Session,
        token_hash: str,
    ) -> EmailVerificationToken | None:
        return session.execute(
            select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_hash)
        ).scalar_one_or_none()

    def mark_email_verification_token_used(
        self,
        session: Session,
        token: EmailVerificationToken,
    ) -> None:
        token.used_at = datetime.now(UTC)
        session.add(token)
        session.flush()


token_repo = TokenRepository()
