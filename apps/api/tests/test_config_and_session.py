"""Unit tests for configuration precedence, production validation, and DB/Redis lifecycle."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import API_ENV_FILE, ROOT_ENV_FILE, Settings
from app.db import session as db_session


def test_env_file_tuple_has_root_then_service_local() -> None:
    env_files = Settings.model_config.get("env_file")
    assert env_files == (str(ROOT_ENV_FILE), str(API_ENV_FILE))


def test_root_env_loads_when_present(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("API_VERSION", raising=False)

    root_env = tmp_path / "root.env"
    missing_api_env = tmp_path / "api.env"
    root_env.write_text("APP_NAME=NEXORA_ROOT\nAPI_VERSION=0.2.0\n", encoding="utf-8")

    settings = Settings(_env_file=(root_env, missing_api_env))
    assert settings.app_name == "NEXORA_ROOT"
    assert settings.api_version == "0.2.0"


def test_service_local_env_overrides_root_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)

    root_env = tmp_path / "root.env"
    api_env = tmp_path / "api.env"
    root_env.write_text("APP_NAME=FROM_ROOT\nLOG_LEVEL=WARNING\n", encoding="utf-8")
    api_env.write_text("APP_NAME=FROM_API\n", encoding="utf-8")

    settings = Settings(_env_file=(root_env, api_env))
    assert settings.app_name == "FROM_API"
    assert settings.log_level == "WARNING"


def test_process_env_overrides_both_env_files(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root_env = tmp_path / "root.env"
    api_env = tmp_path / "api.env"
    root_env.write_text("APP_NAME=FROM_ROOT\n", encoding="utf-8")
    api_env.write_text("APP_NAME=FROM_API\n", encoding="utf-8")
    monkeypatch.setenv("APP_NAME", "FROM_PROCESS")

    settings = Settings(_env_file=(root_env, api_env))
    assert settings.app_name == "FROM_PROCESS"


def test_missing_env_files_do_not_break_startup(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)

    settings = Settings(_env_file=(tmp_path / "missing_root.env", tmp_path / "missing_api.env"))
    assert settings.app_name == "NEXORA"
    assert settings.app_env == "development"


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_dev_default_database_url(env: str) -> None:
    with pytest.raises(ValidationError, match="development default"):
        Settings(
            _env_file=None,
            APP_ENV=env,
            REDIS_URL="redis://:valid_token@redis.internal:6379/0",
            ALLOWED_ORIGINS="https://app.example.com",
        )


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_empty_database_url(env: str) -> None:
    with pytest.raises(ValidationError, match="DATABASE_URL must be set"):
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL="",
            REDIS_URL="redis://:valid_token@redis.internal:6379/0",
            ALLOWED_ORIGINS="https://app.example.com",
        )


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_placeholder_database_url_without_leaking_secret(env: str) -> None:
    secret_candidate = "postgresql+psycopg://nexora:change_me_super_secret@db.internal:5432/prod"
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL=secret_candidate,
            REDIS_URL="redis://:valid_token@redis.internal:6379/0",
            ALLOWED_ORIGINS="https://app.example.com",
        )
    message = str(exc_info.value)
    assert "placeholder" in message
    assert "change_me_super_secret" not in message


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_empty_redis_url(env: str) -> None:
    with pytest.raises(ValidationError, match="REDIS_URL must be set"):
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL="postgresql+psycopg://nexora:real_strong_pw@db.internal:5432/nexora_prod",
            REDIS_URL="",
            ALLOWED_ORIGINS="https://app.example.com",
        )


@pytest.mark.parametrize("env", ["staging", "production"])
def test_prod_rejects_placeholder_redis_url_without_leaking_secret(env: str) -> None:
    redis_candidate = "redis://:replace_with_redis_secret@redis.internal:6379/0"
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            APP_ENV=env,
            DATABASE_URL="postgresql+psycopg://nexora:real_strong_pw@db.internal:5432/nexora_prod",
            REDIS_URL=redis_candidate,
            ALLOWED_ORIGINS="https://app.example.com",
        )
    message = str(exc_info.value)
    assert "placeholder" in message
    assert "replace_with_redis_secret" not in message


def test_prod_allows_explicit_non_default_localhost_database_url() -> None:
    settings = Settings(
        _env_file=None,
        APP_ENV="production",
        DATABASE_URL="postgresql+psycopg://nexora:real_strong_pw@localhost:5432/nexora_prod",
        REDIS_URL="redis://:real_redis_pw@localhost:6379/0",
        JWT_SECRET_KEY="x" * 48,
        COOKIE_SECURE=True,
        ALLOWED_ORIGINS="https://app.example.com",
    )
    assert settings.app_env == "production"


def test_get_engine_sets_connect_timeout_and_pre_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    db_session.dispose_engine()
    captured: dict[str, object] = {}

    fake_engine = MagicMock()

    def fake_create_engine(url: str, **kwargs: object) -> MagicMock:
        captured["url"] = url
        captured.update(kwargs)
        return fake_engine

    monkeypatch.setattr(db_session, "create_engine", fake_create_engine)
    monkeypatch.setattr(
        db_session,
        "get_settings",
        lambda: Settings(
            _env_file=None,
            DATABASE_URL="postgresql+psycopg://nexora:pw@db.internal:5432/nexora",
        ),
    )

    try:
        engine = db_session.get_engine()
        assert engine is fake_engine
        assert captured["pool_pre_ping"] is True
        assert captured["connect_args"] == {"connect_timeout": 2}
    finally:
        db_session.dispose_engine()


@pytest.mark.parametrize("exc", [SQLAlchemyError("db down"), OSError("network unreachable")])
def test_check_database_ready_returns_false_on_error(
    monkeypatch: pytest.MonkeyPatch,
    exc: Exception,
) -> None:
    fake_engine = MagicMock()
    fake_engine.connect.side_effect = exc
    monkeypatch.setattr(db_session, "get_engine", lambda: fake_engine)

    assert db_session.check_database_ready() is False


@pytest.mark.parametrize("exc", [RedisError("redis down"), OSError("connection refused")])
def test_check_redis_ready_returns_false_on_error(
    monkeypatch: pytest.MonkeyPatch,
    exc: Exception,
) -> None:
    fake_client = MagicMock()
    fake_client.ping.side_effect = exc
    monkeypatch.setattr(db_session.Redis, "from_url", lambda *_args, **_kwargs: fake_client)

    assert db_session.check_redis_ready() is False
    fake_client.close.assert_called_once()


def test_dispose_engine_is_noop_when_never_created() -> None:
    db_session.get_engine.cache_clear()
    db_session.get_session_factory.cache_clear()

    db_session.dispose_engine()

    assert db_session.get_engine.cache_info().currsize == 0
    assert db_session.get_session_factory.cache_info().currsize == 0


def test_dispose_engine_disposes_and_clears_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    db_session.get_engine.cache_clear()
    db_session.get_session_factory.cache_clear()
    fake_engine = MagicMock()

    monkeypatch.setattr(db_session, "create_engine", lambda *_args, **_kwargs: fake_engine)
    monkeypatch.setattr(
        db_session,
        "get_settings",
        lambda: Settings(
            _env_file=None,
            DATABASE_URL="postgresql+psycopg://nexora:pw@db.internal:5432/nexora",
        ),
    )

    _ = db_session.get_session_factory()
    assert db_session.get_engine.cache_info().currsize == 1
    assert db_session.get_session_factory.cache_info().currsize == 1

    db_session.dispose_engine()

    fake_engine.dispose.assert_called_once()
    assert db_session.get_engine.cache_info().currsize == 0
    assert db_session.get_session_factory.cache_info().currsize == 0
