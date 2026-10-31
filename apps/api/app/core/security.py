import hashlib
import re
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import settings

# Initialize Argon2id password hasher with secure production parameters
# Argon2id profile: 64MB memory, 2 iterations, 1 parallelism
password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=1,
    hash_len=32,
)

ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 14
PASSWORD_RESET_TOKEN_EXPIRE_MINUTES = 30
EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS = 24
INVITATION_TOKEN_EXPIRE_DAYS = 7


def ensure_utc(dt: datetime) -> datetime:
    """Ensure datetime has UTC tzinfo (handles SQLite naive datetimes)."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def validate_password_policy(password: str) -> list[str]:
    """
    Validates password against strict policy:
    - Minimum length: 9 characters (strictly more than 8)
    - Maximum length: 128 characters
    - At least one uppercase letter [A-Z]
    - At least one lowercase letter [a-z]
    - At least one special character
    Returns a list of all unmet rules, or [] if compliant.
    """
    unmet_rules: list[str] = []

    if len(password) < 9:
        unmet_rules.append("Password must be at least 9 characters long (more than 8)")
    if len(password) > 128:
        unmet_rules.append("Password cannot exceed 128 characters")
    if not re.search(r"[A-Z]", password):
        unmet_rules.append("Password must contain at least one uppercase letter (A-Z)")
    if not re.search(r"[a-z]", password):
        unmet_rules.append("Password must contain at least one lowercase letter (a-z)")
    if not re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?~`]", password):
        unmet_rules.append("Password must contain at least one special character")

    return unmet_rules


def hash_password(password: str) -> str:
    """Hash password using Argon2id."""
    return password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Verify password against Argon2id hash."""
    try:
        return password_hasher.verify(hashed_password, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def needs_rehash(hashed_password: str) -> bool:
    """Check if hash needs rehashing due to parameter changes."""
    try:
        return password_hasher.check_needs_rehash(hashed_password)
    except Exception:
        return False


def generate_secure_token() -> str:
    """Generate a random 256-bit URL-safe token."""
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> str:
    """Compute SHA-256 hash of a raw token for storage."""
    return hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create short-lived JWT access token (15 mins) with sub, role, jti, exp."""
    now = datetime.now(UTC)
    expire = now + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    jti = str(uuid.uuid4())

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }

    return jwt.encode(payload, settings.JWT_SECRET, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate JWT access token."""
    return jwt.decode(
        token,
        settings.JWT_SECRET,
        algorithms=["HS256"],
        options={"require": ["sub", "role", "exp", "jti"]},
    )
