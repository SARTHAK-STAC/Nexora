"""Service layer for authentication cookies, CSRF validation, and refresh-session lifecycle."""

import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Request, Response
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import generate_refresh_token, hash_refresh_token
from app.models.refresh_session import RefreshSession
from app.models.user import User

REFRESH_COOKIE_NAME = "nexora_refresh_token"
CSRF_COOKIE_NAME = "nexora_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
AUTH_COOKIE_PATH = "/api/v1/auth"
_CSRF_TOKEN_BYTES = 32  # 256 bits of entropy


class RefreshTokenError(Exception):
    """Raised when a refresh token cannot be used to rotate a session."""

    def __init__(self, *, clear_cookies: bool = False) -> None:
        super().__init__("Invalid or expired refresh token.")
        self.clear_cookies = clear_cookies


def _as_utc(value: datetime) -> datetime:
    """Normalize naive datetimes (e.g., returned by SQLite) to UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def set_auth_cookies(
    response: Response,
    *,
    raw_refresh_token: str,
    expires_at: datetime,
    settings: Settings,
) -> str:
    """Set HttpOnly refresh-token cookie and readable double-submit CSRF cookie."""
    max_age = settings.refresh_token_expire_days * 86400
    csrf_token = secrets.token_urlsafe(_CSRF_TOKEN_BYTES)

    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_refresh_token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path=AUTH_COOKIE_PATH,
        max_age=max_age,
        expires=_as_utc(expires_at),
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=settings.cookie_secure,
        samesite="lax",
        path=AUTH_COOKIE_PATH,
        max_age=max_age,
        expires=_as_utc(expires_at),
    )
    return csrf_token


def clear_auth_cookies(response: Response, *, settings: Settings) -> None:
    """Clear refresh and CSRF cookies using matching scope attributes."""
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=AUTH_COOKIE_PATH,
        samesite="lax",
        secure=settings.cookie_secure,
        httponly=True,
    )
    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path=AUTH_COOKIE_PATH,
        samesite="lax",
        secure=settings.cookie_secure,
        httponly=False,
    )


def verify_csrf_double_submit(request: Request) -> bool:
    """Validate double-submit CSRF cookie against X-CSRF-Token header in constant time."""
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_token = request.headers.get(CSRF_HEADER_NAME, "")
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token.encode("utf-8"), header_token.encode("utf-8"))


def issue_refresh_session(
    db: Session,
    *,
    user_id: uuid.UUID,
    settings: Settings,
    now: datetime | None = None,
) -> tuple[str, RefreshSession]:
    """Create and persist a hashed refresh session, returning `(raw_token, session)`."""
    issued_at = _as_utc(now or datetime.now(UTC))
    expires_at = issued_at + timedelta(days=settings.refresh_token_expire_days)
    raw_token = generate_refresh_token()
    session = RefreshSession(
        user_id=user_id,
        token_hash=hash_refresh_token(raw_token),
        expires_at=expires_at,
    )
    db.add(session)
    db.flush()
    return raw_token, session


def _collect_token_family_ids(db: Session, start_session: RefreshSession) -> list[uuid.UUID]:
    """Traverse the replacement chain forward and backward to isolate one token family."""
    user_sessions = db.scalars(
        select(RefreshSession).where(RefreshSession.user_id == start_session.user_id)
    ).all()
    by_id = {row.id: row for row in user_sessions}
    parents_by_child: dict[uuid.UUID, list[uuid.UUID]] = {}
    for row in user_sessions:
        if row.replaced_by_id is not None:
            parents_by_child.setdefault(row.replaced_by_id, []).append(row.id)

    visited: set[uuid.UUID] = set()
    stack: list[uuid.UUID] = [start_session.id]
    while stack:
        current_id = stack.pop()
        if current_id in visited:
            continue
        visited.add(current_id)
        current = by_id.get(current_id)
        if current is not None and current.replaced_by_id is not None:
            stack.append(current.replaced_by_id)
        for parent_id in parents_by_child.get(current_id, []):
            stack.append(parent_id)

    return list(visited)


def revoke_token_family(
    db: Session,
    *,
    session: RefreshSession,
    now: datetime | None = None,
) -> int:
    """Revoke every unrevoked session in the same replacement chain as `session`."""
    revoked_at = _as_utc(now or datetime.now(UTC))
    family_ids = _collect_token_family_ids(db, session)
    result = db.execute(
        update(RefreshSession)
        .where(
            RefreshSession.id.in_(family_ids),
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=revoked_at)
    )
    return int(result.rowcount or 0)


def _select_session_for_update(db: Session, token_hash: str) -> RefreshSession | None:
    stmt = select(RefreshSession).where(RefreshSession.token_hash == token_hash)
    # Row-level locking on PostgreSQL; SQLite ignores/omits FOR UPDATE syntax.
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    return db.scalar(stmt)


def rotate_refresh_session(
    db: Session,
    *,
    raw_token: str,
    settings: Settings,
    now: datetime | None = None,
) -> tuple[str, RefreshSession, User]:
    """Atomically rotate a refresh token with replay detection and family revocation."""
    current_time = _as_utc(now or datetime.now(UTC))
    token_hash = hash_refresh_token(raw_token)
    session = _select_session_for_update(db, token_hash)

    if session is None:
        raise RefreshTokenError(clear_cookies=True)

    # Replay detection: presenting an already revoked or replaced token revokes the whole family.
    if session.revoked_at is not None or session.replaced_by_id is not None:
        revoke_token_family(db, session=session, now=current_time)
        db.commit()
        raise RefreshTokenError(clear_cookies=True)

    if _as_utc(session.expires_at) <= current_time:
        raise RefreshTokenError(clear_cookies=True)

    user = db.get(User, session.user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        revoke_token_family(db, session=session, now=current_time)
        db.commit()
        raise RefreshTokenError(clear_cookies=True)

    # Insert replacement first so its UUID satisfies the replaced_by_id FK.
    try:
        new_raw_token, replacement = issue_refresh_session(
            db,
            user_id=session.user_id,
            settings=settings,
            now=current_time,
        )

        # Atomic conditional state transition ensures the same token can never rotate twice.
        update_result = db.execute(
            update(RefreshSession)
            .where(
                RefreshSession.id == session.id,
                RefreshSession.revoked_at.is_(None),
                RefreshSession.replaced_by_id.is_(None),
            )
            .values(revoked_at=current_time, replaced_by_id=replacement.id)
        )
        if update_result.rowcount != 1:
            db.rollback()
            raise RefreshTokenError(clear_cookies=True)

        db.commit()
    except (IntegrityError, OperationalError) as exc:
        db.rollback()
        raise RefreshTokenError(clear_cookies=False) from exc

    db.refresh(replacement)
    return new_raw_token, replacement, user


def revoke_single_session(
    db: Session,
    *,
    raw_token: str,
    now: datetime | None = None,
) -> None:
    """Revoke only the identified refresh session (idempotent; never affects other families)."""
    if not raw_token:
        return
    current_time = _as_utc(now or datetime.now(UTC))
    token_hash = hash_refresh_token(raw_token)
    db.execute(
        update(RefreshSession)
        .where(
            RefreshSession.token_hash == token_hash,
            RefreshSession.revoked_at.is_(None),
        )
        .values(revoked_at=current_time)
    )
    db.commit()
