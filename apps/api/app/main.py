from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_v1_router
from app.cli import auto_bootstrap_admin
from app.core.config import settings
from app.core.errors import register_error_handlers
from app.core.logging import logger, setup_logging
from app.core.middleware import RequestIDMiddleware, SecurityHeadersMiddleware


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Startup
    setup_logging(settings.LOG_LEVEL)
    logger.info(
        f"Starting Brightloop API in {settings.ENVIRONMENT} mode",
        extra={"environment": settings.ENVIRONMENT, "app_base_url": settings.APP_BASE_URL},
    )
    try:
        auto_bootstrap_admin()
    except Exception as e:
        logger.error(f"Error during admin bootstrap: {e}", exc_info=True)
    yield
    # Shutdown
    logger.info("Shutting down Brightloop API")


def create_app() -> FastAPI:
    """
    Application factory for Brightloop Subscription Management Platform.
    Configures CORS, Request-ID tracing, JSON structured logging, error envelopes, and routes.
    """
    app = FastAPI(
        title="Brightloop Subscription Platform API",
        description="Core API for Brightloop Subscription, Billing, and Invoicing Management.",
        version="0.1.0",
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url="/api/v1/redoc",
        lifespan=lifespan,
    )

    # 1. Custom Request-ID & Security Headers Middleware
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestIDMiddleware)

    # 2. CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    # 3. Register uniform error envelope handlers
    register_error_handlers(app)

    # 4. Mount API v1 Routers
    app.include_router(api_v1_router, prefix="/api/v1")

    @app.get("/health", tags=["Health"])
    def root_health():
        return {"status": "ok"}

    return app


# Instance for Uvicorn
app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
