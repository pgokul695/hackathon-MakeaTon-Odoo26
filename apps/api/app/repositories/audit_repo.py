"""
Audit repository for tracking security-sensitive and business operations.
"""

import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


class AuditRepository:
    def record(
        self,
        session: Session,
        action: str,
        entity_type: str,
        actor_user_id: uuid.UUID | None = None,
        entity_id: str | None = None,
        ip: str | None = None,
        metadata: dict | None = None,
    ) -> AuditLog:
        entry = AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            ip=ip,
            metadata_=metadata or {},
        )
        session.add(entry)
        session.flush()
        return entry


audit_repo = AuditRepository()
