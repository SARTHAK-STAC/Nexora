"""Versioned user registration, login, refresh-token rotation, and logout endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps.auth import get_current_user
from app.core.config import Settings, get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    normalize_email,
    verify_password,
)
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RegisterRequest,
    UserResponse,
)
from app.services.auth_sessions import (
    REFRESH_COOKIE_NAME,
    RefreshTokenError,
    clear_auth_cookies,
    issue_refresh_session,
    revoke_single_session,
    rotate_refresh_session,
    set_auth_cookies,
    verify_csrf_double_submit,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_INVALID_CREDENTIALS_DETAIL = "Invalid email or password."
_INVALID_REFRESH_DETAIL = "Invalid or expired refresh token."
_CSRF_FAILURE_DETAIL = "CSRF validation failed."


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register_user(
    payload: RegisterRequest,
    db: Session = Depends(get_db),  # noqa: B008
) -> UserResponse:
    """Register a standard USER account using normalized email and Argon2id hashing."""
    normalized_email = normalize_email(str(payload.email))

    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=UserRole.USER,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    db.refresh(user)
    return UserResponse.model_validate(user)


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue access token + HttpOnly refresh cookie",
)
def login_user(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> LoginResponse:
    """Authenticate credentials without revealing account existence or status."""
    normalized_email = normalize_email(str(payload.email))
    user = db.scalar(select(User).where(User.email == normalized_email))

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=_INVALID_CREDENTIALS_DETAIL,
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active or user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=_INVALID_CREDENTIALS_DETAIL,
            headers={"WWW-Authenticate": "Bearer"},
        )

    raw_refresh, session = issue_refresh_session(db, user_id=user.id, settings=settings)
    db.commit()

    set_auth_cookies(
        response,
        raw_refresh_token=raw_refresh,
        expires_at=session.expires_at,
        settings=settings,
    )
    access_token = create_access_token(user.id, user.role, settings=settings)
    return LoginResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


def _unauthorized_refresh_response(*, settings: Settings, clear_cookies: bool) -> JSONResponse:
    error_response = JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": _INVALID_REFRESH_DETAIL},
        headers={"WWW-Authenticate": "Bearer"},
    )
    if clear_cookies:
        clear_auth_cookies(error_response, settings=settings)
    return error_response


@router.post(
    "/refresh",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Rotate refresh token cookie and issue a new access token",
)
def refresh_tokens(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> LoginResponse | JSONResponse:
    """Rotate opaque refresh token using double-submit CSRF validation and replay detection."""
    if not verify_csrf_double_submit(request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=_CSRF_FAILURE_DETAIL,
        )

    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        return _unauthorized_refresh_response(settings=settings, clear_cookies=True)

    try:
        new_raw_refresh, new_session, user = rotate_refresh_session(
            db,
            raw_token=raw_refresh,
            settings=settings,
        )
    except RefreshTokenError as exc:
        return _unauthorized_refresh_response(settings=settings, clear_cookies=exc.clear_cookies)

    set_auth_cookies(
        response,
        raw_refresh_token=new_raw_refresh,
        expires_at=new_session.expires_at,
        settings=settings,
    )
    access_token = create_access_token(user.id, user.role, settings=settings)
    return LoginResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke current refresh session and clear auth cookies",
)
def logout_user(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),  # noqa: B008
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> LogoutResponse:
    """Idempotently revoke only the current refresh session and clear auth cookies."""
    if not verify_csrf_double_submit(request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=_CSRF_FAILURE_DETAIL,
        )

    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME, "")
    revoke_single_session(db, raw_token=raw_refresh)
    clear_auth_cookies(response, settings=settings)
    return LogoutResponse()


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Return the currently authenticated user's profile",
)
def get_me(
    current_user: User = Depends(get_current_user),  # noqa: B008
) -> UserResponse:
    """Return authoritative database user details without mutating state or tokens."""
    return UserResponse.model_validate(current_user)
