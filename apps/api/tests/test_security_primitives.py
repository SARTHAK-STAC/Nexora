"""Security-focused tests for Task 004B.2 authentication primitives."""

import base64
import json
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import (
    InvalidTokenError,
    build_password_hasher,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    normalize_email,
    password_needs_rehash,
    verify_password,
    verify_refresh_token,
)
from app.models.enums import UserRole

_TEST_JWT_SECRET = "synthetic_test_jwt_signing_secret_32_bytes_plus_ok"
_OTHER_JWT_SECRET = "different_synthetic_signing_secret_32_bytes_plus"


def _settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "_env_file": None,
        "APP_ENV": "test",
        "JWT_SECRET_KEY": _TEST_JWT_SECRET,
        "JWT_ALGORITHM": "HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES": 30,
        "REFRESH_TOKEN_EXPIRE_DAYS": 7,
    }
    defaults.update(overrides)
    return Settings(**defaults)


# ---------------------------------------------------------------------------
# Email normalization
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Alice@Example.COM", "alice@example.com"),
        ("  bob.smith@nexora.test  ", "bob.smith@nexora.test"),
        ("\tUSER+tag@Example.Org\n", "user+tag@example.org"),
    ],
)
def test_normalize_email(raw: str, expected: str) -> None:
    assert normalize_email(raw) == expected


# ---------------------------------------------------------------------------
# Password hashing & verification (Argon2id)
# ---------------------------------------------------------------------------


def test_password_hash_verify_and_malformed_hash() -> None:
    # Use lighter test parameters for fast execution while still exercising Argon2id.
    fast_hasher = build_password_hasher(time_cost=1, memory_cost=8192, parallelism=1)
    hashed_a = hash_password("StrongPass!123", hasher=fast_hasher)
    hashed_b = hash_password("StrongPass!123", hasher=fast_hasher)

    assert hashed_a.startswith("$argon2id$")
    assert hashed_a != hashed_b  # unique random salt per hash
    assert verify_password("StrongPass!123", hashed_a, hasher=fast_hasher) is True
    assert verify_password("WrongPass!123", hashed_a, hasher=fast_hasher) is False
    assert verify_password("", hashed_a, hasher=fast_hasher) is False
    assert verify_password("StrongPass!123", "", hasher=fast_hasher) is False
    assert verify_password("StrongPass!123", "not-a-valid-argon2-hash", hasher=fast_hasher) is False

    with pytest.raises(ValueError, match="empty"):
        hash_password("", hasher=fast_hasher)


def test_password_rehash_detection_when_parameters_change() -> None:
    old_hasher = build_password_hasher(time_cost=1, memory_cost=8192, parallelism=1)
    new_hasher = build_password_hasher(time_cost=2, memory_cost=16384, parallelism=1)

    stored_hash = hash_password("RehashMe!123", hasher=old_hasher)
    assert password_needs_rehash(stored_hash, hasher=old_hasher) is False
    assert password_needs_rehash(stored_hash, hasher=new_hasher) is True
    assert password_needs_rehash("malformed-hash", hasher=new_hasher) is False


# ---------------------------------------------------------------------------
# JWT access tokens
# ---------------------------------------------------------------------------


def test_jwt_create_and_decode_required_claims() -> None:
    user_id = uuid.uuid4()
    now = datetime.now(UTC).replace(microsecond=0)
    cfg = _settings(ACCESS_TOKEN_EXPIRE_MINUTES=15)

    token = create_access_token(user_id, UserRole.ADMIN, settings=cfg, now=now)
    claims = decode_access_token(token, settings=cfg)

    assert claims.sub == user_id
    assert claims.role == UserRole.ADMIN
    assert len(claims.jti) >= 16
    assert claims.token_type == "access"
    assert claims.iat.tzinfo == UTC
    assert claims.exp.tzinfo == UTC
    assert claims.exp - claims.iat == timedelta(minutes=15)


def test_jwt_rejects_expired_token() -> None:
    cfg = _settings(ACCESS_TOKEN_EXPIRE_MINUTES=5)
    past = datetime.now(UTC) - timedelta(hours=1)
    expired_token = create_access_token(uuid.uuid4(), UserRole.USER, settings=cfg, now=past)

    with pytest.raises(InvalidTokenError) as exc_info:
        decode_access_token(expired_token, settings=cfg)
    assert _TEST_JWT_SECRET not in str(exc_info.value)


def test_jwt_rejects_invalid_signature_without_leaking_secret() -> None:
    token = create_access_token(
        uuid.uuid4(),
        UserRole.USER,
        settings=_settings(JWT_SECRET_KEY=_OTHER_JWT_SECRET),
    )
    with pytest.raises(InvalidTokenError) as exc_info:
        decode_access_token(token, settings=_settings())
    assert _TEST_JWT_SECRET not in str(exc_info.value)
    assert _OTHER_JWT_SECRET not in str(exc_info.value)


def test_jwt_rejects_wrong_token_type() -> None:
    now = datetime.now(UTC)
    payload = {
        "sub": str(uuid.uuid4()),
        "role": UserRole.USER.value,
        "jti": "test-jti-value",
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "type": "refresh",
    }
    token = jwt.encode(payload, _TEST_JWT_SECRET, algorithm="HS256")
    with pytest.raises(InvalidTokenError, match="token type"):
        decode_access_token(token, settings=_settings())


@pytest.mark.parametrize("missing_claim", ["sub", "role", "jti", "iat", "exp", "type"])
def test_jwt_rejects_missing_required_claim(missing_claim: str) -> None:
    now = datetime.now(UTC)
    payload = {
        "sub": str(uuid.uuid4()),
        "role": UserRole.USER.value,
        "jti": "test-jti-value",
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "type": "access",
    }
    del payload[missing_claim]
    token = jwt.encode(payload, _TEST_JWT_SECRET, algorithm="HS256")

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=_settings())


@pytest.mark.parametrize(
    "bad_override",
    [
        {"sub": "not-a-uuid"},
        {"role": "superadmin"},
        {"jti": "   "},
        {"jti": 12345},
    ],
)
def test_jwt_rejects_malformed_claims(bad_override: dict[str, object]) -> None:
    now = datetime.now(UTC)
    payload: dict[str, object] = {
        "sub": str(uuid.uuid4()),
        "role": UserRole.USER.value,
        "jti": "valid-jti",
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "type": "access",
    }
    payload.update(bad_override)
    token = jwt.encode(payload, _TEST_JWT_SECRET, algorithm="HS256")

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings=_settings())


def test_jwt_rejects_none_algorithm_and_algorithm_confusion() -> None:
    # Craft an unsigned alg=none token manually.
    header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).rstrip(
        b"="
    )
    now = datetime.now(UTC)
    body_dict = {
        "sub": str(uuid.uuid4()),
        "role": "admin",
        "jti": "none-jti",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=15)).timestamp()),
        "type": "access",
    }
    body = base64.urlsafe_b64encode(json.dumps(body_dict).encode()).rstrip(b"=")
    unsigned_token = f"{header.decode()}.{body.decode()}."

    with pytest.raises(InvalidTokenError):
        decode_access_token(unsigned_token, settings=_settings())

    # Token signed with HS384 must be rejected when HS256 is pinned in configuration.
    hs384_token = create_access_token(
        uuid.uuid4(),
        UserRole.ADMIN,
        settings=_settings(JWT_ALGORITHM="HS384"),
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(hs384_token, settings=_settings(JWT_ALGORITHM="HS256"))


# ---------------------------------------------------------------------------
# Refresh tokens (opaque CSPRNG + SHA-256)
# ---------------------------------------------------------------------------


def test_refresh_token_generation_hashing_and_verification() -> None:
    t1 = generate_refresh_token()
    t2 = generate_refresh_token()

    assert t1 != t2
    assert len(t1) >= 48
    assert t1.count(".") == 0  # opaque token, not a JWT

    h1_a = hash_refresh_token(t1)
    h1_b = hash_refresh_token(t1)
    assert h1_a == h1_b  # deterministic for DB lookup
    assert len(h1_a) == 64
    assert all(ch in "0123456789abcdef" for ch in h1_a)

    assert verify_refresh_token(t1, h1_a) is True
    assert verify_refresh_token(t2, h1_a) is False
    assert verify_refresh_token("", h1_a) is False
    assert verify_refresh_token(t1, "") is False


# ---------------------------------------------------------------------------
# Configuration boundaries
# ---------------------------------------------------------------------------


def test_settings_rejects_invalid_jwt_algorithm_and_expiration_bounds() -> None:
    with pytest.raises(ValidationError):
        _settings(JWT_ALGORITHM="none")

    with pytest.raises(ValidationError):
        _settings(JWT_ALGORITHM="RS256")

    with pytest.raises(ValidationError):
        _settings(ACCESS_TOKEN_EXPIRE_MINUTES=0)

    with pytest.raises(ValidationError):
        _settings(ACCESS_TOKEN_EXPIRE_MINUTES=1441)

    with pytest.raises(ValidationError):
        _settings(REFRESH_TOKEN_EXPIRE_DAYS=0)

    with pytest.raises(ValidationError):
        _settings(REFRESH_TOKEN_EXPIRE_DAYS=91)

    assert _settings(ACCESS_TOKEN_EXPIRE_MINUTES=1).access_token_expire_minutes == 1
    assert _settings(ACCESS_TOKEN_EXPIRE_MINUTES=1440).access_token_expire_minutes == 1440
    assert _settings(REFRESH_TOKEN_EXPIRE_DAYS=1).refresh_token_expire_days == 1
    assert _settings(REFRESH_TOKEN_EXPIRE_DAYS=90).refresh_token_expire_days == 90


# ---------------------------------------------------------------------------
# Task 004B.2.1 defensive hardening regression tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bad_claims",
    [
        {"iat": True},
        {"exp": True},
        {"iat": False},
        {"iat": float("nan")},
        {"exp": float("inf")},
        {"iat": float("-inf")},
        {"exp": 10**20},
        {"exp": 10**1000},
        {"iat": 10**1000},
        {"sub": 12345},
        {"role": 99},
    ],
)
def test_jwt_rejects_defensive_malformed_claims(bad_claims: dict[str, object]) -> None:
    now = int(datetime.now(UTC).timestamp())
    payload: dict[str, object] = {
        "sub": str(uuid.uuid4()),
        "role": UserRole.USER.value,
        "jti": "valid-jti-value",
        "iat": now,
        "exp": now + 900,
        "type": "access",
    }
    payload.update(bad_claims)
    token = jwt.encode(payload, _TEST_JWT_SECRET, algorithm="HS256")

    with pytest.raises(InvalidTokenError) as exc_info:
        decode_access_token(token, settings=_settings())
    assert _TEST_JWT_SECRET not in str(exc_info.value)


def test_jwt_rejects_exp_not_after_iat_and_future_iat() -> None:
    now = int(datetime.now(UTC).timestamp())

    # exp == iat
    same_ts = {
        "sub": str(uuid.uuid4()),
        "role": UserRole.USER.value,
        "jti": "same-ts-jti",
        "iat": now + 300,
        "exp": now + 300,
        "type": "access",
    }
    with pytest.raises(InvalidTokenError):
        decode_access_token(
            jwt.encode(same_ts, _TEST_JWT_SECRET, algorithm="HS256"), settings=_settings()
        )

    # exp < iat
    reversed_ts = {**same_ts, "iat": now + 60, "exp": now + 30}
    with pytest.raises(InvalidTokenError):
        decode_access_token(
            jwt.encode(reversed_ts, _TEST_JWT_SECRET, algorithm="HS256"), settings=_settings()
        )

    # future iat beyond 60s clock-skew tolerance
    future_iat = {
        "sub": str(uuid.uuid4()),
        "role": UserRole.USER.value,
        "jti": "future-iat-jti",
        "iat": now + 300,
        "exp": now + 900,
        "type": "access",
    }
    with pytest.raises(InvalidTokenError):
        decode_access_token(
            jwt.encode(future_iat, _TEST_JWT_SECRET, algorithm="HS256"), settings=_settings()
        )


def test_verify_refresh_token_rejects_malformed_stored_hashes() -> None:
    raw = generate_refresh_token()
    assert verify_refresh_token(raw, "too-short") is False
    assert verify_refresh_token(raw, "z" * 64) is False  # non-hexadecimal
    assert verify_refresh_token(raw, "a" * 63) is False  # 63 chars
    assert verify_refresh_token(raw, "a" * 65) is False  # 65 chars
    assert verify_refresh_token(raw, None) is False  # type: ignore[arg-type]
    assert verify_refresh_token(raw, 12345) is False  # type: ignore[arg-type]
