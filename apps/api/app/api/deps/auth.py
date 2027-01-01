"""Reusable authentication dependency resolving the active database User."""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import get_db
from app.models.user import User

_bearer_scheme = HTTPBearer(auto_error=False)
_UNAUTHORIZED_DETAIL = "Could not validate credentials."


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=_UNAUTHORIZED_DETAIL,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),  # noqa: B008
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> User:
    """Authenticate a Bearer JWT access token and load the authoritative DB User.

    Always returns a generic 401 Unauthorized with `WWW-Authenticate: Bearer` on
    missing, malformed, expired, or invalid tokens and on missing, inactive, or
    soft-deleted accounts.
    """
    if credentials is None or credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise _unauthorized()

    try:
        claims = decode_access_token(credentials.credentials, settings=settings)
    except InvalidTokenError as exc:
        raise _unauthorized() from exc

    user = db.get(User, claims.sub)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise _unauthorized()

    return user
