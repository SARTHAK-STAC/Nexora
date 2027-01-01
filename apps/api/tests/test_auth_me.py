"""Tests for Task 004B.4 get_current_user dependency and GET /api/v1/auth/me."""

import uuid
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models import User
from app.models.enums import UserRole
from app.services.auth_sessions import REFRESH_COOKIE_NAME

_TEST_JWT_SECRET = "synthetic_auth_me_jwt_secret_key_32_bytes_minimum"


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        _env_file=None,
        APP_ENV="test",
        DATABASE_URL="postgresql+psycopg://nexora:test@localhost:5432/nexora_test",
        JWT_SECRET_KEY=_TEST_JWT_SECRET,
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
    )


@pytest.fixture
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    app = create_app(test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client


def _register_and_login(
    client: TestClient,
    email: str = "me@example.com",
    password: str = "StrongPassword!123",
    full_name: str = "Test Member",
) -> tuple[str, str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200
    body = login.json()
    raw_refresh = login.cookies.get(REFRESH_COOKIE_NAME, "")
    return body["access_token"], raw_refresh, body["user"]["id"]


def _assert_unauthorized(response) -> None:  # type: ignore[no-untyped-def]
    assert response.status_code == 401
    assert response.json()["detail"] == "Could not validate credentials."
    assert response.headers.get("www-authenticate") == "Bearer"


def test_me_returns_authenticated_user_without_sensitive_fields(client: TestClient) -> None:
    access_token, _, user_id = _register_and_login(client)
    resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == user_id
    assert body["email"] == "me@example.com"
    assert body["full_name"] == "Test Member"
    assert body["role"] == UserRole.USER.value
    assert body["is_active"] is True
    assert "password_hash" not in body
    assert "deleted_at" not in body
    assert "refresh_sessions" not in body
    assert "set-cookie" not in {k.lower() for k in resp.headers}


def test_me_rejects_missing_authorization_header(client: TestClient) -> None:
    _assert_unauthorized(client.get("/api/v1/auth/me"))


def test_me_rejects_invalid_and_malformed_bearer_tokens(client: TestClient) -> None:
    _assert_unauthorized(
        client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    )
    _assert_unauthorized(client.get("/api/v1/auth/me", headers={"Authorization": "Basic abc123"}))
    _assert_unauthorized(client.get("/api/v1/auth/me", headers={"Authorization": "Bearer "}))


def test_me_rejects_expired_access_token(
    client: TestClient,
    test_settings: Settings,
) -> None:
    _, _, user_id = _register_and_login(client, email="expired-me@example.com")
    expired = create_access_token(
        uuid.UUID(user_id),
        UserRole.USER,
        settings=test_settings,
        now=datetime.now(UTC) - timedelta(hours=2),
    )
    _assert_unauthorized(
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    )


def test_me_rejects_refresh_token_as_bearer_token(client: TestClient) -> None:
    _, raw_refresh, _ = _register_and_login(client, email="refresh-as-access@example.com")
    assert raw_refresh
    _assert_unauthorized(
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {raw_refresh}"})
    )


def test_me_rejects_unknown_user_uuid(
    client: TestClient,
    test_settings: Settings,
) -> None:
    token = create_access_token(uuid.uuid4(), UserRole.USER, settings=test_settings)
    _assert_unauthorized(
        client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    )


def test_me_rejects_inactive_and_soft_deleted_users_with_unexpired_token(
    client: TestClient,
    db_session: Session,
) -> None:
    tok1, _, _ = _register_and_login(client, email="inact-me@example.com")
    user1 = db_session.scalar(select(User).where(User.email == "inact-me@example.com"))
    assert user1 is not None
    user1.is_active = False
    db_session.commit()
    _assert_unauthorized(client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok1}"}))

    tok2, _, _ = _register_and_login(client, email="del-me@example.com")
    user2 = db_session.scalar(select(User).where(User.email == "del-me@example.com"))
    assert user2 is not None
    user2.deleted_at = datetime.now(UTC)
    db_session.commit()
    _assert_unauthorized(client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok2}"}))


def test_me_reflects_current_database_role_over_stale_jwt_claim(
    client: TestClient,
    db_session: Session,
) -> None:
    # Login issues JWT containing role='user'.
    access_token, _, _ = _register_and_login(client, email="promoted@example.com")
    user = db_session.scalar(select(User).where(User.email == "promoted@example.com"))
    assert user is not None
    user.role = UserRole.ADMIN
    db_session.commit()

    resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == UserRole.ADMIN.value
