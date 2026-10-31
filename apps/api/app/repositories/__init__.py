"""
Repository module exports.
"""

from app.repositories.audit_repo import AuditRepository
from app.repositories.invitation_repo import InvitationRepository
from app.repositories.outbox_repo import OutboxRepository
from app.repositories.token_repo import TokenRepository
from app.repositories.user_repo import UserRepository

user_repo = UserRepository()
token_repo = TokenRepository()
invitation_repo = InvitationRepository()
outbox_repo = OutboxRepository()
audit_repo = AuditRepository()

__all__ = [
    "AuditRepository",
    "InvitationRepository",
    "OutboxRepository",
    "TokenRepository",
    "UserRepository",
    "audit_repo",
    "invitation_repo",
    "outbox_repo",
    "token_repo",
    "user_repo",
]
