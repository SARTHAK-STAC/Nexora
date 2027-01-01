"""Integration tests for Task 004B.3.1 user registration and login API endpoints."""

from collections.abc import Generator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import decode_access_token, verify_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models import User
from app.models.enums import UserRole

_TEST_JWT_SECRET = "synthetic_auth_api_jwt_secret_key_32_bytes_minimum"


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
        ACCESS_TOKEN_EXPIRE_MINUTES=20,
    )


@pytest.fixture
def client(db_session: Session, test_settings: Settings) -> Generator[TestClient, None, None]:
    app = create_app(test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# Registration tests
# ---------------------------------------------------------------------------


def test_register_success_normalizes_email_and_hashes_password(
    client: TestClient,
    db_session: Session,
) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  Alice.Tester@Example.COM  ",
            "password": "StrongPassword!123",
            "full_name": "  Alice Tester  ",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "alice.tester@example.com"
    assert body["full_name"] == "Alice Tester"
    assert body["role"] == UserRole.USER.value
    assert body["is_active"] is True
    assert "password_hash" not in body
    assert "password" not in body
    assert "StrongPassword!123" not in response.text

    stored = db_session.scalar(select(User).where(User.email == "alice.tester@example.com"))
    assert stored is not None
    assert stored.role == UserRole.USER
    assert stored.password_hash != "StrongPassword!123"
    assert stored.password_hash.startswith("$argon2id$")
    assert verify_password("StrongPassword!123", stored.password_hash) is True


def test_register_rejects_duplicate_email_case_insensitively(client: TestClient) -> None:
    first = client.post(
        "/api/v1/auth/register",
        json={"email": "dup@example.com", "password": "StrongPassword!123"},
    )
    assert first.status_code == 201

    second = client.post(
        "/api/v1/auth/register",
        json={"email": "DUP@Example.COM", "password": "AnotherPassword!123"},
    )
    assert second.status_code == 409


def test_register_blocks_client_role_assignment(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@example.com",
            "password": "StrongPassword!123",
            "role": "admin",
        },
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"email": "not-an-email", "password": "StrongPassword!123"},
        {"email": "shortpw@example.com", "password": "short"},
        {"email": "missingpw@example.com"},
    ],
)
def test_register_rejects_invalid_input(client: TestClient, bad_payload: dict[str, object]) -> None:
    response = client.post("/api/v1/auth/register", json=bad_payload)
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# Login tests
# ---------------------------------------------------------------------------


def test_login_success_returns_valid_access_token_without_secrets(
    client: TestClient,
    test_settings: Settings,
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "investor@example.com",
            "password": "StrongPassword!123",
            "full_name": "Test Investor",
        },
    )
    assert reg.status_code == 201
    user_id = reg.json()["id"]

    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "  INVESTOR@Example.COM ",
            "password": "StrongPassword!123",
        },
    )
    assert login.status_code == 200
    body = login.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 20 * 60
    assert "refresh_token" not in body
    assert "password_hash" not in body["user"]
    assert "StrongPassword!123" not in login.text
    # Refresh cookie is HttpOnly; raw refresh token never appears in JSON.
    set_cookie_headers = login.headers.get_list("set-cookie")
    assert any("nexora_refresh_token=" in h and "HttpOnly" in h for h in set_cookie_headers)
    assert any("nexora_csrf_token=" in h for h in set_cookie_headers)

    claims = decode_access_token(body["access_token"], settings=test_settings)
    assert str(claims.sub) == user_id
    assert claims.role == UserRole.USER
    assert claims.token_type == "access"


def test_login_generic_401_for_wrong_password_and_unknown_email(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "known@example.com", "password": "StrongPassword!123"},
    )

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "known@example.com", "password": "WrongPassword!999"},
    )
    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "unknown@example.com", "password": "WrongPassword!999"},
    )

    assert wrong_pw.status_code == 401
    assert unknown.status_code == 401
    assert wrong_pw.json()["detail"] == unknown.json()["detail"] == "Invalid email or password."
    assert wrong_pw.headers.get("www-authenticate") == "Bearer"
    assert unknown.headers.get("www-authenticate") == "Bearer"


def test_login_rejects_inactive_and_soft_deleted_accounts(
    client: TestClient,
    db_session: Session,
) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "inactive@example.com", "password": "StrongPassword!123"},
    )
    inactive = db_session.scalar(select(User).where(User.email == "inactive@example.com"))
    assert inactive is not None
    inactive.is_active = False
    db_session.commit()

    resp_inactive = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@example.com", "password": "StrongPassword!123"},
    )
    assert resp_inactive.status_code == 401
    assert resp_inactive.json()["detail"] == "Invalid email or password."

    client.post(
        "/api/v1/auth/register",
        json={"email": "deleted@example.com", "password": "StrongPassword!123"},
    )
    deleted = db_session.scalar(select(User).where(User.email == "deleted@example.com"))
    assert deleted is not None
    deleted.deleted_at = datetime.now(UTC)
    db_session.commit()

    resp_deleted = client.post(
        "/api/v1/auth/login",
        json={"email": "deleted@example.com", "password": "StrongPassword!123"},
    )
    assert resp_deleted.status_code == 401
    assert resp_deleted.json()["detail"] == "Invalid email or password."
