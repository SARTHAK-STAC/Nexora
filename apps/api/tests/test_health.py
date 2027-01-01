"""Tests for application initialization, health probes, and configuration validation."""

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import Settings
from app.db.session import check_database_ready, check_redis_ready
from app.main import create_app


def _make_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "APP_NAME": "NEXORA",
        "APP_ENV": "test",
        "APP_DEBUG": False,
        "API_TITLE": "NEXORA API",
        "API_VERSION": "0.1.0",
        "DATABASE_URL": "postgresql+psycopg://nexora:testpass@localhost:5432/nexora_test",
        "REDIS_URL": "redis://localhost:6379/0",
        "ALLOWED_ORIGINS": "http://localhost:3000,http://127.0.0.1:3000",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_app_initializes_with_docs_in_development() -> None:
    app = create_app(_make_settings(APP_ENV="development"))
    with TestClient(app) as client:
        assert client.get("/openapi.json").status_code == 200
        assert client.get("/docs").status_code == 200


def test_app_disables_docs_in_production() -> None:
    app = create_app(
        _make_settings(
            APP_ENV="production",
            DATABASE_URL="postgresql+psycopg://nexora:super_strong_val@db.internal:5432/nexora",
            JWT_SECRET_KEY="a" * 48,
            COOKIE_SECURE=True,
            ALLOWED_ORIGINS="https://app.example.com",
        )
    )
    with TestClient(app) as client:
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/docs").status_code == 404


def test_health_endpoint_returns_ok_without_exposing_secrets() -> None:
    app = create_app(_make_settings())
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "status": "ok",
        "service": "NEXORA",
        "version": "0.1.0",
        "environment": "test",
    }
    assert "testpass" not in response.text
    assert "DATABASE_URL" not in response.text


def test_versioned_health_route_matches_liveness() -> None:
    app = create_app(_make_settings())
    with TestClient(app) as client:
        root_resp = client.get("/health")
        v1_resp = client.get("/api/v1/health")
    assert v1_resp.status_code == 200
    assert v1_resp.json() == root_resp.json()


def test_liveness_stays_ok_when_infrastructure_is_unavailable() -> None:
    app = create_app(_make_settings())
    app.dependency_overrides[check_database_ready] = lambda: False
    app.dependency_overrides[check_redis_ready] = lambda: False

    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_returns_ready_when_dependencies_available() -> None:
    app = create_app(_make_settings())
    app.dependency_overrides[check_database_ready] = lambda: True
    app.dependency_overrides[check_redis_ready] = lambda: True

    with TestClient(app) as client:
        response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok", "redis": "ok"},
    }


@pytest.mark.parametrize(
    ("db_ok", "redis_ok", "expected_db", "expected_redis"),
    [
        (False, True, "unavailable", "ok"),
        (True, False, "ok", "unavailable"),
        (False, False, "unavailable", "unavailable"),
    ],
)
def test_readiness_returns_503_when_dependency_unavailable(
    db_ok: bool,
    redis_ok: bool,
    expected_db: str,
    expected_redis: str,
) -> None:
    app = create_app(_make_settings())
    app.dependency_overrides[check_database_ready] = lambda: db_ok
    app.dependency_overrides[check_redis_ready] = lambda: redis_ok

    with TestClient(app) as client:
        response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "checks": {"database": expected_db, "redis": expected_redis},
    }


def test_settings_parses_cors_origins_and_masks_secrets() -> None:
    settings = _make_settings()
    assert settings.cors_origins_list == ["http://localhost:3000", "http://127.0.0.1:3000"]
    assert "testpass" not in repr(settings)


def test_settings_rejects_debug_in_production() -> None:
    with pytest.raises(ValidationError, match="APP_DEBUG"):
        _make_settings(
            APP_ENV="production",
            APP_DEBUG=True,
            DATABASE_URL="postgresql+psycopg://nexora:strong_val@db.internal:5432/nexora",
        )


def test_settings_rejects_placeholder_db_password_in_production() -> None:
    with pytest.raises(ValidationError, match="placeholder"):
        _make_settings(
            APP_ENV="production",
            DATABASE_URL="postgresql+psycopg://nexora:change_me_local_only@db.internal:5432/nexora",
        )


def test_settings_rejects_wildcard_cors_in_production() -> None:
    with pytest.raises(ValidationError, match="Wildcard CORS"):
        _make_settings(
            APP_ENV="production",
            DATABASE_URL="postgresql+psycopg://nexora:strong_val@db.internal:5432/nexora",
            ALLOWED_ORIGINS="*",
        )
