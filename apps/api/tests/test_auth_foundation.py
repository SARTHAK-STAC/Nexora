"""Tests for Task 004B.1 authentication foundation (config, models, and migration)."""

import hashlib
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import StaticPool, create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import Base
from app.models import RefreshSession, User
from app.models.enums import UserRole

_VALID_PROD_DB = "postgresql+psycopg://nexora:strong_db_pw@db.internal:5432/nexora_prod"
_VALID_PROD_REDIS = "redis://:strong_redis_pw@redis.internal:6379/0"


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Isolated in-memory SQLite session with foreign-key enforcement enabled."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def test_auth_config_defaults_and_secret_masking() -> None:
    settings = Settings(_env_file=None)
    assert settings.jwt_algorithm == "HS256"
    assert settings.access_token_expire_minutes == 30
    assert settings.refresh_token_expire_days == 7
    assert settings.cookie_secure is False
    assert "replace_with_generated_secret_key" not in repr(settings)


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_empty_jwt_secret(env: str) -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY must be set"):
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL=_VALID_PROD_DB,
            REDIS_URL=_VALID_PROD_REDIS,
            JWT_SECRET_KEY="",
            ALLOWED_ORIGINS="https://app.example.com",
        )


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_placeholder_jwt_secret_without_leaking(env: str) -> None:
    placeholder = "replace_with_ultra_sensitive_placeholder_123456"
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL=_VALID_PROD_DB,
            REDIS_URL=_VALID_PROD_REDIS,
            JWT_SECRET_KEY=placeholder,
            ALLOWED_ORIGINS="https://app.example.com",
        )
    message = str(exc_info.value)
    assert "placeholder" in message
    assert placeholder not in message


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_short_jwt_secret_without_leaking(env: str) -> None:
    weak_secret = "too_short_secret_value"
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL=_VALID_PROD_DB,
            REDIS_URL=_VALID_PROD_REDIS,
            JWT_SECRET_KEY=weak_secret,
            ALLOWED_ORIGINS="https://app.example.com",
        )
    message = str(exc_info.value)
    assert "32 characters" in message
    assert weak_secret not in message


def test_user_model_defaults_and_unique_email(db_session: Session) -> None:
    user = User(
        email="alice@example.com",
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$synthetic_hash",
        full_name="Alice Synthetic",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.id is not None
    assert user.role == UserRole.USER
    assert user.is_active is True
    assert user.email_verified_at is None
    assert user.deleted_at is None

    duplicate = User(
        email="alice@example.com",
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$other_hash",
    )
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_refresh_session_uniqueness_rotation_and_cascade_delete(db_session: Session) -> None:
    user = User(
        email="bob@example.com",
        password_hash="$argon2id$v=19$m=65536,t=3,p=4$synthetic_hash",
    )
    db_session.add(user)
    db_session.commit()

    now = datetime.now(UTC)
    s1 = RefreshSession(
        user_id=user.id,
        token_hash=_hash_token("synthetic-refresh-token-1"),
        expires_at=now + timedelta(days=7),
        revoked_at=now,
    )
    s2 = RefreshSession(
        user_id=user.id,
        token_hash=_hash_token("synthetic-refresh-token-2"),
        expires_at=now + timedelta(days=7),
    )
    db_session.add_all([s1, s2])
    db_session.flush()
    s1.replaced_by_id = s2.id
    db_session.commit()

    db_session.refresh(user)
    db_session.refresh(s1)
    assert len(user.refresh_sessions) == 2
    assert s1.replaced_by is not None and s1.replaced_by.id == s2.id

    # Duplicate token hash must be rejected.
    dup_session = RefreshSession(
        user_id=user.id,
        token_hash=_hash_token("synthetic-refresh-token-2"),
        expires_at=now + timedelta(days=7),
    )
    db_session.add(dup_session)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Deleting user cascades to refresh_sessions.
    s2_id = s2.id
    db_session.delete(user)
    db_session.commit()
    assert db_session.get(RefreshSession, s2_id) is None


def test_auth_tables_present_in_metadata() -> None:
    assert "users" in Base.metadata.tables
    assert "refresh_sessions" in Base.metadata.tables
    assert "companies" in Base.metadata.tables
    assert "financial_statements" in Base.metadata.tables
    assert "financial_metrics" in Base.metadata.tables
