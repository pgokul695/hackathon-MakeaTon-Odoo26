"""
Invitation service managing staff invitations lifecycle (create, resend, revoke, list).
"""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationError
from app.core.security import generate_secure_token, hash_token
from app.models.invitation import Invitation
from app.models.user import User, UserRole
from app.repositories import audit_repo, invitation_repo, user_repo
from app.services.email.email_service import email_service


class InvitationService:
    def __init__(self) -> None:
        self.invitation_repo = invitation_repo
        self.user_repo = user_repo
        self.audit_repo = audit_repo
        self.email_service = email_service

    def create_staff_invitation(
        self,
        session: Session,
        admin_user: User,
        email: str,
        full_name: str | None = None,
        ip: str | None = None,
    ) -> Invitation:
        normalized_email = email.strip().lower()

        # Check if an account already exists
        if self.user_repo.get_by_email(session, normalized_email):
            raise ConflictError("A user with this email address already exists")

        # Check if a pending invite already exists
        existing_invite = self.invitation_repo.get_pending_by_email(session, normalized_email)
        if existing_invite:
            raise ConflictError("An active invitation is already pending for this email address")

        raw_token = generate_secure_token()
        token_hash = hash_token(raw_token)
        expires_at = datetime.now(UTC) + timedelta(days=7)

        invite = self.invitation_repo.create_invitation(
            session=session,
            email=normalized_email,
            role=UserRole.STAFF,
            token_hash=token_hash,
            invited_by=admin_user.id,
            expires_at=expires_at,
            full_name=full_name,
        )

        self.email_service.enqueue(
            session=session,
            to_email=invite.email,
            template="staff_invite",
            subject="You've been invited to join Brightloop",
            context={
                "name": invite.full_name or "there",
                "email": invite.email,
                "role": "Staff",
                "inviter_name": admin_user.full_name,
                "token": raw_token,
            },
        )

        self.audit_repo.record(
            session=session,
            actor_user_id=admin_user.id,
            action="invite_created",
            entity_type="invitation",
            entity_id=str(invite.id),
            ip=ip,
            metadata={"email": invite.email, "role": invite.role.value},
        )

        return invite

    def resend_invitation(
        self,
        session: Session,
        admin_user: User,
        invitation_id: uuid.UUID,
        ip: str | None = None,
    ) -> Invitation:
        invite = self.invitation_repo.get_by_id(session, invitation_id)
        if not invite:
            raise NotFoundError("Invitation not found")

        if invite.accepted_at is not None:
            raise ValidationError("Cannot resend an invitation that has already been accepted")

        raw_token = generate_secure_token()
        token_hash = hash_token(raw_token)
        expires_at = datetime.now(UTC) + timedelta(days=7)

        self.invitation_repo.update_token_and_expiry(
            session=session,
            invitation=invite,
            token_hash=token_hash,
            expires_at=expires_at,
        )

        self.email_service.enqueue(
            session=session,
            to_email=invite.email,
            template="staff_invite",
            subject="Reminder: You've been invited to join Brightloop",
            context={
                "name": invite.full_name or "there",
                "email": invite.email,
                "role": "Staff",
                "inviter_name": admin_user.full_name,
                "token": raw_token,
            },
        )

        self.audit_repo.record(
            session=session,
            actor_user_id=admin_user.id,
            action="invite_resent",
            entity_type="invitation",
            entity_id=str(invite.id),
            ip=ip,
        )

        return invite

    def revoke_invitation(
        self,
        session: Session,
        admin_user: User,
        invitation_id: uuid.UUID,
        ip: str | None = None,
    ) -> Invitation:
        invite = self.invitation_repo.get_by_id(session, invitation_id)
        if not invite:
            raise NotFoundError("Invitation not found")

        if invite.accepted_at is not None:
            raise ValidationError("Cannot revoke an invitation that has already been accepted")

        self.invitation_repo.revoke_invitation(session, invite)

        self.audit_repo.record(
            session=session,
            actor_user_id=admin_user.id,
            action="invite_revoked",
            entity_type="invitation",
            entity_id=str(invite.id),
            ip=ip,
        )

        return invite

    def list_invitations(
        self,
        session: Session,
        status: str | None = None,
    ) -> list[Invitation]:
        return self.invitation_repo.list_invitations(session, status=status)


invitation_service = InvitationService()
