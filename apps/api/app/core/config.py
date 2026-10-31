import json
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core environment
    ENVIRONMENT: Literal["development", "production", "staging", "test"] = "development"
    LOG_LEVEL: str = "INFO"

    # Database
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5434/brightloop"

    # Application URLs & CORS
    APP_BASE_URL: str = "http://localhost:8000"
    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: list[str] | str = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    @field_validator("CORS_ORIGINS", mode="after")
    @classmethod
    def assemble_cors_origins(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, list):
            return v
        if isinstance(v, str):
            s = v.strip()
            if not s:
                return []
            if s.startswith("[") and s.endswith("]"):
                try:
                    parsed = json.loads(s)
                    if isinstance(parsed, list):
                        return [str(item).strip() for item in parsed]
                except Exception:
                    pass
            return [item.strip() for item in s.split(",") if item.strip()]
        return []

    # Currency & Business Time
    DEFAULT_CURRENCY: str = "INR"
    BUSINESS_TIMEZONE: str = "Asia/Kolkata"

    # Subscription settings
    SUBSCRIPTION_NUMBER_PREFIX: str = "SUB-"
    SUBSCRIPTION_DEFAULT_VALIDITY_DAYS: int = 30
    NOTIFY_CUSTOMER_ON_LIFECYCLE: bool = True

    # Phase 1: Authentication & Email
    JWT_SECRET: str = "dev_secret_key_change_in_production"
    RESEND_API_KEY: str = ""
    EMAIL_FROM: str = "Brightloop <billing@brightloop.software>"
    EMAIL_REPLY_TO: str = "support@brightloop.software"
    ADMIN_EMAIL: str = ""
    ADMIN_PASSWORD: str = ""
    STRIPE_SECRET_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""

    @property
    def is_dev(self) -> bool:
        return self.ENVIRONMENT in ("development", "test")

    @model_validator(mode="after")
    def validate_production_requirements(self) -> "Settings":
        if self.ENVIRONMENT in ("production", "staging"):
            missing = []
            if not self.DATABASE_URL or "localhost" in self.DATABASE_URL:
                missing.append("DATABASE_URL (must not be empty or localhost in production)")
            if not self.JWT_SECRET:
                missing.append("JWT_SECRET")
            if missing:
                details = ", ".join(missing)
                raise ValueError(
                    f"Production environment configuration error. Missing or invalid: {details}"
                )
        return self


settings = Settings()
