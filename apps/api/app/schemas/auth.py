"""
Pydantic v2 schemas for authentication endpoints.
"""

from pydantic import BaseModel, EmailStr, Field

from app.schemas.user import UserResponse


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str = Field(..., min_length=1, max_length=120)
    company_name: str | None = Field(None, max_length=120)
    phone: str | None = Field(None, max_length=40)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 900  # 15 minutes in seconds
    user: UserResponse


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class VerifyEmailRequest(BaseModel):
    token: str


class AcceptInviteRequest(BaseModel):
    token: str
    full_name: str = Field(..., min_length=1, max_length=120)
    password: str


class InviteValidationResponse(BaseModel):
    email: str
    role: str
    full_name: str | None = None


class MessageResponse(BaseModel):
    message: str
    status: str = "ok"
