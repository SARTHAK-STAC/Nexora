"""Comprehensive tests for Task 004B.3.2 refresh-token rotation, replay detection, CSRF, logout."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.security import decode_access_token, hash_refresh_token
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models import RefreshSession, User
from app.services.auth_sessions import (
    AUTH_COOKIE_PATH,
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    REFRESH_COOKIE_NAME,
    RefreshTokenError,
    rotate_refresh_session,
)

_TEST_JWT_SECRET = "synthetic_refresh_session_jwt_secret_32_bytes_ok"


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
        REFRESH_TOKEN_EXPIRE_DAYS=7,
        COOKIE_SECURE=False,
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
    email: str = "session@example.com",
    password: str = "StrongPassword!123",
) -> tuple[str, str, dict[str, str]]:
    """Register (if needed) and login; return (raw_refresh, csrf_token, set_cookie_headers)."""
    client.post("/api/v1/auth/register", json={"email": email, "password": password})
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    raw_refresh = resp.cookies.get(REFRESH_COOKIE_NAME, "")
    csrf_token = resp.cookies.get(CSRF_COOKIE_NAME, "")
    assert raw_refresh and csrf_token
    headers = {h.split("=", 1)[0]: h for h in resp.headers.get_list("set-cookie")}
    return raw_refresh, csrf_token, headers


def _extract_cookie_pair(resp) -> tuple[str, str]:  # type: ignore[no-untyped-def]
    return resp.cookies.get(REFRESH_COOKIE_NAME, ""), resp.cookies.get(CSRF_COOKIE_NAME, "")


def test_login_persists_hashed_refresh_session_and_cookie_attributes(
    client: TestClient,
    db_session: Session,
) -> None:
    raw_refresh, csrf_token, cookie_headers = _register_and_login(client)

    refresh_header = cookie_headers[REFRESH_COOKIE_NAME]
    csrf_header = cookie_headers[CSRF_COOKIE_NAME]
    assert "HttpOnly" in refresh_header
    assert f"Path={AUTH_COOKIE_PATH}" in refresh_header
    assert "SameSite=lax" in refresh_header
    assert "HttpOnly" not in csrf_header
    assert f"Path={AUTH_COOKIE_PATH}" in csrf_header
    assert csrf_token

    stored = db_session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(raw_refresh))
    )
    assert stored is not None
    assert stored.token_hash != raw_refresh
    assert stored.revoked_at is None
    assert stored.replaced_by_id is None


@pytest.mark.parametrize("env", ["staging", "production"])
def test_settings_requires_cookie_secure_in_staging_and_production(env: str) -> None:
    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL="postgresql+psycopg://nexora:strong_db_pw@db.internal:5432/prod",
            REDIS_URL="redis://:strong_redis_pw@redis.internal:6379/0",
            JWT_SECRET_KEY="s" * 48,
            COOKIE_SECURE=False,
            ALLOWED_ORIGINS="https://app.example.com",
        )


def test_successful_refresh_rotates_token_and_links_chain(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    old_refresh, csrf_token, _ = _register_and_login(client)

    resp = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: old_refresh, CSRF_COOKIE_NAME: csrf_token},
        headers={CSRF_HEADER_NAME: csrf_token},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert "refresh_token" not in body

    new_refresh, new_csrf = _extract_cookie_pair(resp)
    assert new_refresh and new_refresh != old_refresh
    assert new_csrf
    assert new_refresh not in resp.text

    claims = decode_access_token(body["access_token"], settings=test_settings)
    assert claims.token_type == "access"

    old_session = db_session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(old_refresh))
    )
    new_session = db_session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(new_refresh))
    )
    assert old_session is not None and new_session is not None
    assert old_session.revoked_at is not None
    assert old_session.replaced_by_id == new_session.id
    assert new_session.revoked_at is None


def test_invalid_refresh_cases_return_401_or_403(
    client: TestClient,
    db_session: Session,
) -> None:
    raw_refresh, csrf_token, _ = _register_and_login(client)

    # Missing CSRF header -> 403
    no_csrf = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: raw_refresh, CSRF_COOKIE_NAME: csrf_token},
    )
    assert no_csrf.status_code == 403

    # Mismatched CSRF token -> 403
    bad_csrf = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: raw_refresh, CSRF_COOKIE_NAME: csrf_token},
        headers={CSRF_HEADER_NAME: "wrong-csrf-token"},
    )
    assert bad_csrf.status_code == 403

    # Missing refresh cookie -> 401 (clear client cookie jar left over from login)
    client.cookies.clear()
    missing = client.post(
        "/api/v1/auth/refresh",
        cookies={CSRF_COOKIE_NAME: csrf_token},
        headers={CSRF_HEADER_NAME: csrf_token},
    )
    assert missing.status_code == 401

    # Unknown refresh token -> 401 + cleared cookies
    unknown = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: "unknown-opaque-token", CSRF_COOKIE_NAME: csrf_token},
        headers={CSRF_HEADER_NAME: csrf_token},
    )
    assert unknown.status_code == 401
    assert any("Max-Age=0" in h for h in unknown.headers.get_list("set-cookie"))

    # Expired token -> 401
    session = db_session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(raw_refresh))
    )
    assert session is not None
    session.expires_at = datetime.now(UTC) - timedelta(seconds=5)
    db_session.commit()

    expired = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: raw_refresh, CSRF_COOKIE_NAME: csrf_token},
        headers={CSRF_HEADER_NAME: csrf_token},
    )
    assert expired.status_code == 401


def test_refresh_rejects_inactive_and_soft_deleted_user(
    client: TestClient,
    db_session: Session,
) -> None:
    r1, c1, _ = _register_and_login(client, email="inact-ref@example.com")
    user1 = db_session.scalar(select(User).where(User.email == "inact-ref@example.com"))
    assert user1 is not None
    user1.is_active = False
    db_session.commit()

    resp1 = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: r1, CSRF_COOKIE_NAME: c1},
        headers={CSRF_HEADER_NAME: c1},
    )
    assert resp1.status_code == 401

    r2, c2, _ = _register_and_login(client, email="del-ref@example.com")
    user2 = db_session.scalar(select(User).where(User.email == "del-ref@example.com"))
    assert user2 is not None
    user2.deleted_at = datetime.now(UTC)
    db_session.commit()

    resp2 = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: r2, CSRF_COOKIE_NAME: c2},
        headers={CSRF_HEADER_NAME: c2},
    )
    assert resp2.status_code == 401


def test_replay_detection_revokes_entire_family_only(
    client: TestClient,
    db_session: Session,
) -> None:
    # Family A: login -> rotate twice (t0 -> t1 -> t2)
    t0, c0, _ = _register_and_login(client, email="replay@example.com")
    r1 = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: t0, CSRF_COOKIE_NAME: c0},
        headers={CSRF_HEADER_NAME: c0},
    )
    t1, c1 = _extract_cookie_pair(r1)
    r2 = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: t1, CSRF_COOKIE_NAME: c1},
        headers={CSRF_HEADER_NAME: c1},
    )
    t2, c2 = _extract_cookie_pair(r2)

    # Family B: separate independent login for the SAME user (must stay valid!)
    resp_b = client.post(
        "/api/v1/auth/login",
        json={"email": "replay@example.com", "password": "StrongPassword!123"},
    )
    tb, cb = _extract_cookie_pair(resp_b)

    # Replay oldest token t0 -> 401 + clear cookies + revoke t0, t1, t2!
    replay_resp = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: t0, CSRF_COOKIE_NAME: c0},
        headers={CSRF_HEADER_NAME: c0},
    )
    assert replay_resp.status_code == 401
    assert any("Max-Age=0" in h for h in replay_resp.headers.get_list("set-cookie"))

    for tok in (t0, t1, t2):
        row = db_session.scalar(
            select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(tok))
        )
        assert row is not None and row.revoked_at is not None

    # Attempting to use descendant t2 now fails.
    descendant_resp = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: t2, CSRF_COOKIE_NAME: c2},
        headers={CSRF_HEADER_NAME: c2},
    )
    assert descendant_resp.status_code == 401

    # Unrelated Family B remains valid!
    family_b_resp = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: tb, CSRF_COOKIE_NAME: cb},
        headers={CSRF_HEADER_NAME: cb},
    )
    assert family_b_resp.status_code == 200


def test_simulated_concurrent_rotation_allows_only_one_winner(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    """Simulated single-token double-consume (SQLite lacks PostgreSQL FOR UPDATE row locks)."""
    raw_token, _, _ = _register_and_login(client, email="race@example.com")

    new_token, replacement, _user = rotate_refresh_session(
        db_session,
        raw_token=raw_token,
        settings=test_settings,
    )
    assert new_token != raw_token

    # Second attempt with the exact same token must fail and revoke replacement.
    with pytest.raises(RefreshTokenError):
        rotate_refresh_session(db_session, raw_token=raw_token, settings=test_settings)

    all_sessions = db_session.scalars(select(RefreshSession)).all()
    assert len(all_sessions) == 2  # no orphaned third session created
    for s in all_sessions:
        assert s.revoked_at is not None
    assert replacement.revoked_at is not None


def test_logout_revokes_only_current_session_and_is_idempotent(
    client: TestClient,
    db_session: Session,
) -> None:
    ta, ca, _ = _register_and_login(client, email="logout@example.com")
    resp_b = client.post(
        "/api/v1/auth/login",
        json={"email": "logout@example.com", "password": "StrongPassword!123"},
    )
    tb, cb = _extract_cookie_pair(resp_b)

    # Invalid CSRF does NOT log out session A.
    bad_csrf = client.post(
        "/api/v1/auth/logout",
        cookies={REFRESH_COOKIE_NAME: ta, CSRF_COOKIE_NAME: ca},
        headers={CSRF_HEADER_NAME: "bad"},
    )
    assert bad_csrf.status_code == 403
    row_a = db_session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(ta))
    )
    assert row_a is not None and row_a.revoked_at is None

    # Valid logout revokes only session A and clears cookies.
    out1 = client.post(
        "/api/v1/auth/logout",
        cookies={REFRESH_COOKIE_NAME: ta, CSRF_COOKIE_NAME: ca},
        headers={CSRF_HEADER_NAME: ca},
    )
    assert out1.status_code == 200
    assert out1.json() == {"status": "logged_out"}
    assert any("Max-Age=0" in h for h in out1.headers.get_list("set-cookie"))

    db_session.refresh(row_a)
    assert row_a.revoked_at is not None

    # Repeated logout is safe and idempotent.
    out2 = client.post(
        "/api/v1/auth/logout",
        cookies={REFRESH_COOKIE_NAME: ta, CSRF_COOKIE_NAME: ca},
        headers={CSRF_HEADER_NAME: ca},
    )
    assert out2.status_code == 200
    assert out2.json() == {"status": "logged_out"}

    # Unrelated session B remains valid.
    refresh_b = client.post(
        "/api/v1/auth/refresh",
        cookies={REFRESH_COOKIE_NAME: tb, CSRF_COOKIE_NAME: cb},
        headers={CSRF_HEADER_NAME: cb},
    )
    assert refresh_b.status_code == 200

    # Logout with unknown cookie returns 200, clears cookies with matching attributes.
    out_unknown = client.post(
        "/api/v1/auth/logout",
        cookies={REFRESH_COOKIE_NAME: "unknown-token", CSRF_COOKIE_NAME: "csrf-ok"},
        headers={CSRF_HEADER_NAME: "csrf-ok"},
    )
    assert out_unknown.status_code == 200
    assert out_unknown.json() == {"status": "logged_out"}
    deleted_headers = {h.split("=", 1)[0]: h for h in out_unknown.headers.get_list("set-cookie")}
    assert "Max-Age=0" in deleted_headers[REFRESH_COOKIE_NAME]
    assert f"Path={AUTH_COOKIE_PATH}" in deleted_headers[REFRESH_COOKIE_NAME]
    assert "SameSite=lax" in deleted_headers[REFRESH_COOKIE_NAME]
    assert "HttpOnly" in deleted_headers[REFRESH_COOKIE_NAME]
    assert "Max-Age=0" in deleted_headers[CSRF_COOKIE_NAME]
    assert f"Path={AUTH_COOKIE_PATH}" in deleted_headers[CSRF_COOKIE_NAME]


def test_non_ascii_csrf_fails_closed() -> None:
    from types import SimpleNamespace

    from app.services.auth_sessions import verify_csrf_double_submit

    fake_req = SimpleNamespace(
        cookies={CSRF_COOKIE_NAME: "valid-csrf-cookie"},
        headers={CSRF_HEADER_NAME: "tökén-non-ascii"},
    )
    assert verify_csrf_double_submit(fake_req) is False  # type: ignore[arg-type]

    matching_non_ascii = SimpleNamespace(
        cookies={CSRF_COOKIE_NAME: "tökén-non-ascii"},
        headers={CSRF_HEADER_NAME: "tökén-non-ascii"},
    )
    assert verify_csrf_double_submit(matching_non_ascii) is True  # type: ignore[arg-type]


def test_rotation_rolls_back_replacement_when_conditional_update_matches_zero_rows(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    raw_token, _, _ = _register_and_login(client, email="rollback@example.com")
    original_execute = db_session.execute

    class _ZeroRowResult:
        rowcount = 0

    def fake_execute(statement, *args, **kwargs):  # type: ignore[no-untyped-def]
        if str(statement).lstrip().upper().startswith("UPDATE"):
            return _ZeroRowResult()
        return original_execute(statement, *args, **kwargs)

    monkeypatch.setattr(db_session, "execute", fake_execute)

    with pytest.raises(RefreshTokenError):
        rotate_refresh_session(db_session, raw_token=raw_token, settings=test_settings)

    # Restore real execute and confirm no orphaned replacement session was persisted.
    monkeypatch.setattr(db_session, "execute", original_execute)
    sessions = db_session.scalars(select(RefreshSession)).all()
    assert len(sessions) == 1
    assert sessions[0].revoked_at is None
    assert sessions[0].replaced_by_id is None
