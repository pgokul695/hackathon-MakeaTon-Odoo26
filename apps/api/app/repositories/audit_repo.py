"""
Audit repository for tracking security-sensitive and business operations.
"""

import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


class AuditRepository:
    def record(
        self,
        session: Session | None = None,
        action: str = "",
        entity_type: str = "",
        actor_user_id: uuid.UUID | None = None,
        entity_id: str | None = None,
        ip: str | None = None,
        metadata: dict | None = None,
        *,
        db: Session | None = None,
        user_id: uuid.UUID | None = None,
        target_type: str | None = None,
        target_id: str | None = None,
        details: dict | None = None,
    ) -> AuditLog:
        s = session if session is not None else db
        if s is None:
            raise ValueError("session or db is required for audit recording")
        actual_actor = actor_user_id if actor_user_id is not None else user_id
        actual_entity_type = entity_type or target_type or ""
        actual_entity_id = entity_id or target_id
        actual_metadata = metadata or details or {}
        entry = AuditLog(
            actor_user_id=actual_actor,
            action=action,
            entity_type=actual_entity_type,
            entity_id=actual_entity_id,
            ip=ip,
            metadata_=actual_metadata,
        )
        s.add(entry)
        s.flush()
        return entry

    def log(self, *args, **kwargs) -> AuditLog:
        return self.record(*args, **kwargs)


audit_repo = AuditRepository()
