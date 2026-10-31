from datetime import UTC, datetime

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.core.logging import logger
from app.db.session import get_db

router = APIRouter(prefix="/health", tags=["Health"])


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="Liveness status of the API service")
    environment: str = Field(description="Current deployment environment")
    timestamp: str = Field(description="Current UTC timestamp")


class ReadinessResponse(BaseModel):
    status: str = Field(default="ready", description="Overall readiness status")
    database: str = Field(default="connected", description="Database connectivity status")
    timestamp: str = Field(description="Current UTC timestamp")


@router.get(
    "",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Liveness Probe",
    description="Returns HTTP 200 if the web process is running and responding to requests.",
)
def get_liveness() -> HealthResponse:
    return HealthResponse(
        status="ok",
        environment=settings.ENVIRONMENT,
        timestamp=datetime.now(UTC).isoformat(),
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    status_code=status.HTTP_200_OK,
    summary="Readiness Probe",
    description="Validates active connectivity to the PostgreSQL database via SELECT 1.",
)
def get_readiness(db: Session = Depends(get_db)) -> ReadinessResponse:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        logger.error(f"Readiness probe failed database check: {exc}")
        raise AppError(
            message="Database connectivity check failed",
            code="DATABASE_UNAVAILABLE",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            details=str(exc) if settings.is_dev else None,
        ) from exc

    return ReadinessResponse(
        status="ready",
        database="connected",
        timestamp=datetime.now(UTC).isoformat(),
    )
