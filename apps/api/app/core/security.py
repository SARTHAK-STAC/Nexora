"""Authentication security primitives — Argon2id, JWT access tokens, refresh tokens, email.

Pure, framework-independent module (no FastAPI routes, DB sessions, or logging of secrets).
"""

import hashlib
import hmac
import math
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jwt.exceptions import PyJWTError

from app.core.config import Settings, get_settings
from app.models.enums import UserRole

ALLOWED_JWT_ALGORITHMS: frozenset[str] = frozenset({"HS256", "HS384", "HS512"})
_REQUIRED_ACCESS_CLAIMS: list[str] = ["sub", "role", "jti", "iat", "exp", "type"]
_REFRESH_TOKEN_BYTES = 48  # 384 bits of entropy
_SHA256_HEX_LENGTH = 64
_HEX_DIGITS: frozenset[str] = frozenset("0123456789abcdefABCDEF")
# Small tolerance for minor NTP drift between issuing and verifying clocks.
_MAX_CLOCK_SKEW = timedelta(seconds=60)


class InvalidTokenError(ValueError):
    """Raised when an access token is missing, malformed, expired, or fails verification."""


@dataclass(frozen=True)
class AccessTokenClaims:
    """Validated claims extracted from a verified JWT access token."""

    sub: uuid.UUID
    role: UserRole
    jti: str
    iat: datetime
    exp: datetime
    token_type: Literal["access"]


def normalize_email(email: str) -> str:
    """Normalize an email address consistently for lookup and storage."""
    return email.strip().lower()


def build_password_hasher(
    *,
    time_cost: int = 3,
    memory_cost: int = 65536,
    parallelism: int = 4,
    hash_len: int = 32,
    salt_len: int = 16,
) -> PasswordHasher:
    """Construct an Argon2id PasswordHasher with memory-hard defaults."""
    return PasswordHasher(
        time_cost=time_cost,
        memory_cost=memory_cost,
        parallelism=parallelism,
        hash_len=hash_len,
        salt_len=salt_len,
        type=Type.ID,
    )


_DEFAULT_PASSWORD_HASHER = build_password_hasher()


def hash_password(password: str, *, hasher: PasswordHasher | None = None) -> str:
    """Hash a non-empty plaintext password using Argon2id."""
    if not password:
        raise ValueError("Password cannot be empty.")
    active_hasher = hasher or _DEFAULT_PASSWORD_HASHER
    return active_hasher.hash(password)


def verify_password(
    password: str,
    password_hash: str,
    *,
    hasher: PasswordHasher | None = None,
) -> bool:
    """Verify a plaintext password against a stored Argon2id hash.

    Returns False safely for mismatches, empty inputs, or malformed hashes.
    """
    if not password or not password_hash:
        return False
    active_hasher = hasher or _DEFAULT_PASSWORD_HASHER
    try:
        return active_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def password_needs_rehash(
    password_hash: str,
    *,
    hasher: PasswordHasher | None = None,
) -> bool:
    """Return True if a valid stored hash should be rehashed under current parameters."""
    if not password_hash:
        return False
    active_hasher = hasher or _DEFAULT_PASSWORD_HASHER
    try:
        return active_hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


def generate_refresh_token() -> str:
    """Generate a cryptographically secure opaque refresh token (not a JWT)."""
    return secrets.token_urlsafe(_REFRESH_TOKEN_BYTES)


def hash_refresh_token(raw_token: str) -> str:
    """Return the deterministic SHA-256 hex digest of a raw refresh token."""
    if not raw_token:
        raise ValueError("Refresh token cannot be empty.")
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_refresh_token(raw_token: str, stored_hash: str) -> bool:
    """Verify a raw refresh token against its stored SHA-256 hex digest in constant time.

    Safely rejects non-string, wrong-length, and non-hexadecimal stored hashes.
    """
    if not isinstance(raw_token, str) or not isinstance(stored_hash, str):
        return False
    if not raw_token or len(stored_hash) != _SHA256_HEX_LENGTH:
        return False
    if not all(ch in _HEX_DIGITS for ch in stored_hash):
        return False
    candidate_hash = hash_refresh_token(raw_token)
    return hmac.compare_digest(candidate_hash, stored_hash.lower())


def _resolve_jwt_algorithm(settings: Settings) -> str:
    algorithm = settings.jwt_algorithm
    if algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise InvalidTokenError("Unsupported JWT signing algorithm configured.")
    return algorithm


def create_access_token(
    user_id: uuid.UUID,
    role: UserRole,
    *,
    settings: Settings | None = None,
    now: datetime | None = None,
) -> str:
    """Issue a signed JWT access token with strictly required claims and UTC timestamps."""
    active_settings = settings or get_settings()
    algorithm = _resolve_jwt_algorithm(active_settings)
    secret = active_settings.jwt_secret_key.get_secret_value()
    if not secret:
        raise InvalidTokenError("JWT signing key is not configured.")

    issued_at = (now or datetime.now(UTC)).astimezone(UTC)
    expires_at = issued_at + timedelta(minutes=active_settings.access_token_expire_minutes)

    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "jti": secrets.token_urlsafe(24),
        "iat": issued_at,
        "exp": expires_at,
        "type": "access",
    }
    return jwt.encode(payload, secret, algorithm=algorithm)


def decode_access_token(
    token: str,
    *,
    settings: Settings | None = None,
) -> AccessTokenClaims:
    """Decode and strictly validate a JWT access token.

    Explicitly pins permitted signing algorithms from configuration — never trusts
    the algorithm declared in the incoming token header.
    """
    if not token or not isinstance(token, str):
        raise InvalidTokenError("Invalid or expired access token.")

    active_settings = settings or get_settings()
    algorithm = _resolve_jwt_algorithm(active_settings)
    secret = active_settings.jwt_secret_key.get_secret_value()
    if not secret:
        raise InvalidTokenError("JWT signing key is not configured.")

    try:
        decoded = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            options={"require": _REQUIRED_ACCESS_CLAIMS},
        )
    except PyJWTError as exc:
        raise InvalidTokenError("Invalid or expired access token.") from exc

    if decoded.get("type") != "access":
        raise InvalidTokenError("Invalid token type.")

    try:
        sub_raw = decoded["sub"]
        role_raw = decoded["role"]
        if not isinstance(sub_raw, str) or not isinstance(role_raw, str):
            raise ValueError("Invalid identity or role claim type.")
        sub = uuid.UUID(sub_raw)
        role = UserRole(role_raw)

        jti = decoded["jti"]
        if not isinstance(jti, str) or not jti.strip():
            raise ValueError("Invalid jti claim.")

        iat_raw = decoded["iat"]
        exp_raw = decoded["exp"]
        if isinstance(iat_raw, bool) or isinstance(exp_raw, bool):
            raise ValueError("Boolean timestamp claims are not allowed.")
        if not isinstance(iat_raw, int | float) or not isinstance(exp_raw, int | float):
            raise ValueError("Invalid timestamp claims.")
        if not math.isfinite(iat_raw) or not math.isfinite(exp_raw):
            raise ValueError("Non-finite timestamp claims are not allowed.")

        iat = datetime.fromtimestamp(iat_raw, tz=UTC)
        exp = datetime.fromtimestamp(exp_raw, tz=UTC)
        if exp <= iat:
            raise ValueError("Token expiration must follow issuance time.")
        if iat > datetime.now(UTC) + _MAX_CLOCK_SKEW:
            raise ValueError("Token issued-at timestamp is in the future.")
    except (KeyError, ValueError, TypeError, OverflowError, OSError) as exc:
        raise InvalidTokenError("Invalid or malformed access token claims.") from exc

    return AccessTokenClaims(
        sub=sub,
        role=role,
        jti=jti,
        iat=iat,
        exp=exp,
        token_type="access",
    )
