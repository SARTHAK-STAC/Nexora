"""Database engine creation, session factory, and connectivity checks."""

from collections.abc import Generator
from functools import lru_cache

from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

DEFAULT_DB_CONNECT_TIMEOUT_SECONDS = 2


@lru_cache
def get_engine() -> Engine:
    """Create and cache the SQLAlchemy database engine."""
    settings = get_settings()
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_pre_ping=True,
        connect_args={"connect_timeout": DEFAULT_DB_CONNECT_TIMEOUT_SECONDS},
        future=True,
    )


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Return a cached SQLAlchemy session factory bound to the shared engine."""
    return sessionmaker(autocommit=False, autoflush=False, bind=get_engine(), future=True)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session and ensuring cleanup."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


def dispose_engine() -> None:
    """Dispose the cached database engine and clear session factory cache."""
    if get_engine.cache_info().currsize > 0:
        get_engine().dispose()
        get_engine.cache_clear()
    get_session_factory.cache_clear()


def check_database_ready() -> bool:
    """Return True if PostgreSQL responds to a lightweight connectivity probe."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, OSError):
        return False


def check_redis_ready() -> bool:
    """Return True if Redis responds to PING."""
    settings = get_settings()
    client: Redis | None = None
    try:
        client = Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        return bool(client.ping())
    except (RedisError, OSError, ValueError):
        return False
    finally:
        if client is not None:
            client.close()
