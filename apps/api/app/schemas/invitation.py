"""
Pydantic v2 schemas for staff invitations.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


class InviteStaffRequest(BaseModel):
    email: EmailStr
    full_name: str | None = Field(None, max_length=120)


class InvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: UserRole
    full_name: str | None = None
    invited_by: uuid.UUID
    expires_at: datetime
    accepted_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime
