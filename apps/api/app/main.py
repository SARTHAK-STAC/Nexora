"""FastAPI application entry point for the NEXORA backend."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.calculations import router as calculations_router
from app.api.routes.companies import router as companies_router
from app.api.routes.financials import router as financials_router
from app.api.routes.health import router as health_router
from app.api.routes.quality import router as quality_router
from app.core.config import Settings, get_settings
from app.db.session import dispose_engine

logger = logging.getLogger("nexora.api")


def _configure_logging(log_level: str) -> None:
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    logging.getLogger("nexora").setLevel(log_level)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    _configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "Starting %s (version=%s, env=%s)",
            resolved_settings.api_title,
            resolved_settings.api_version,
            resolved_settings.app_env,
        )
        yield
        dispose_engine()
        logger.info("Stopped %s", resolved_settings.api_title)

    application = FastAPI(
        title=resolved_settings.api_title,
        version=resolved_settings.api_version,
        debug=resolved_settings.app_debug,
        docs_url="/docs" if resolved_settings.docs_enabled else None,
        redoc_url="/redoc" if resolved_settings.docs_enabled else None,
        openapi_url="/openapi.json" if resolved_settings.docs_enabled else None,
        lifespan=lifespan,
    )

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: resolved_settings

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(auth_router, prefix=resolved_settings.api_v1_prefix)
    application.include_router(companies_router, prefix=resolved_settings.api_v1_prefix)
    application.include_router(financials_router, prefix=resolved_settings.api_v1_prefix)
    application.include_router(calculations_router, prefix=resolved_settings.api_v1_prefix)
    application.include_router(quality_router, prefix=resolved_settings.api_v1_prefix)

    return application


app = create_app()
