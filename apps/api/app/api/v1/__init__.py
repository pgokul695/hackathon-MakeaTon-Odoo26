from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.rbac_demo import router as rbac_demo_router
from app.api.v1.users import router as users_router
from app.core.config import settings

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(admin_router)

# Mount RBAC demo routes in non-production environments
if settings.ENVIRONMENT != "production":
    api_v1_router.include_router(rbac_demo_router)

__all__ = ["api_v1_router"]
