"""Application liveness and infrastructure readiness endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.db.session import check_database_ready, check_redis_ready

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Non-sensitive application liveness payload."""

    status: Literal["ok"]
    service: str
    version: str
    environment: str


class ReadinessChecks(BaseModel):
    """Explicit readiness state for local infrastructure dependencies."""

    database: Literal["ok", "unavailable"]
    redis: Literal["ok", "unavailable"]


class ReadinessResponse(BaseModel):
    """Readiness probe payload without secrets or internal error details."""

    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks


def _build_liveness(settings: Settings) -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.api_version,
        environment=settings.app_env,
    )


@router.get("/health", response_model=HealthResponse, summary="Application liveness check")
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:  # noqa: B008
    """Report whether the FastAPI process is alive.

    Intentionally independent of PostgreSQL and Redis availability.
    """
    return _build_liveness(settings)


@router.get(
    "/api/v1/health",
    response_model=HealthResponse,
    summary="Versioned application liveness check",
)
def health_check_v1(settings: Settings = Depends(get_settings)) -> HealthResponse:  # noqa: B008
    """Versioned alias for application liveness."""
    return _build_liveness(settings)


@router.get(
    "/api/v1/health/ready",
    response_model=ReadinessResponse,
    summary="Infrastructure readiness check",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
def readiness_check(
    response: Response,
    db_ready: bool = Depends(check_database_ready),  # noqa: B008
    redis_ready: bool = Depends(check_redis_ready),  # noqa: B008
) -> ReadinessResponse:
    """Explicitly check PostgreSQL and Redis connectivity.

    Returns 200 when both dependencies are reachable and 503 otherwise.
    Never exposes credentials, connection URLs, or exception tracebacks.
    """
    all_ready = db_ready and redis_ready
    if not all_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if all_ready else "not_ready",
        checks=ReadinessChecks(
            database="ok" if db_ready else "unavailable",
            redis="ok" if redis_ready else "unavailable",
        ),
    )
