import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PaymentTermCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    days_due: int = Field(default=0, ge=0)


class PaymentTermUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    days_due: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class PaymentTermResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    days_due: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
