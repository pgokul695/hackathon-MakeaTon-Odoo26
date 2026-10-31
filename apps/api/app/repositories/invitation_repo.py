"""
Invitation repository for staff member invitations.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.invitation import Invitation
from app.models.user import UserRole


class InvitationRepository:
    def create_invitation(
        self,
        session: Session,
        email: str,
        role: UserRole,
        token_hash: str,
        invited_by: uuid.UUID,
        expires_at: datetime,
        full_name: str | None = None,
    ) -> Invitation:
        invitation = Invitation(
            email=email.strip().lower(),
            role=role,
            token_hash=token_hash,
            invited_by=invited_by,
            expires_at=expires_at,
            full_name=full_name.strip() if full_name else None,
        )
        session.add(invitation)
        session.flush()
        return invitation

    def get_by_id(self, session: Session, invitation_id: uuid.UUID) -> Invitation | None:
        return session.execute(
            select(Invitation).where(Invitation.id == invitation_id)
        ).scalar_one_or_none()

    def get_by_hash(self, session: Session, token_hash: str) -> Invitation | None:
        return session.execute(
            select(Invitation).where(Invitation.token_hash == token_hash)
        ).scalar_one_or_none()

    def get_pending_by_email(self, session: Session, email: str) -> Invitation | None:
        now = datetime.now(UTC)
        normalized = email.strip().lower()
        return session.execute(
            select(Invitation).where(
                func.lower(Invitation.email) == normalized,
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
                Invitation.expires_at > now,
            )
        ).scalar_one_or_none()

    def list_invitations(
        self,
        session: Session,
        status: str | None = None,
    ) -> list[Invitation]:
        now = datetime.now(UTC)
        stmt = select(Invitation).order_by(Invitation.created_at.desc())

        if status == "pending":
            stmt = stmt.where(
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
                Invitation.expires_at > now,
            )
        elif status == "accepted":
            stmt = stmt.where(Invitation.accepted_at.is_not(None))
        elif status == "revoked":
            stmt = stmt.where(Invitation.revoked_at.is_not(None))
        elif status == "expired":
            stmt = stmt.where(
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
                Invitation.expires_at <= now,
            )

        return list(session.execute(stmt).scalars().all())

    def update_token_and_expiry(
        self,
        session: Session,
        invitation: Invitation,
        token_hash: str,
        expires_at: datetime,
    ) -> None:
        invitation.token_hash = token_hash
        invitation.expires_at = expires_at
        invitation.revoked_at = None
        session.add(invitation)
        session.flush()

    def mark_accepted(self, session: Session, invitation: Invitation) -> None:
        invitation.accepted_at = datetime.now(UTC)
        session.add(invitation)
        session.flush()

    def revoke_invitation(self, session: Session, invitation: Invitation) -> None:
        invitation.revoked_at = datetime.now(UTC)
        session.add(invitation)
        session.flush()


invitation_repo = InvitationRepository()
