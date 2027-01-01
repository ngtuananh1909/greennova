"""Security helpers: Argon2 + legacy Django PBKDF2-SHA256, PyJWT, CSRF, and signed tokens."""

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings

_ARGON2_HASHER = PasswordHasher()


@dataclass(frozen=True)
class PasswordVerifyResult:
    """Result of verifying a password against a stored hash."""

    valid: bool
    needs_rehash: bool = False


class JWTError(Exception):
    """Base error for JWT encoding/decoding."""


class TokenExpiredError(JWTError):
    """Raised when a JWT has expired."""


class TokenInvalidError(JWTError):
    """Raised when a JWT fails validation."""


def hash_password(plain_password: str) -> str:
    """Hash a password using Argon2id via argon2-cffi."""
    return _ARGON2_HASHER.hash(plain_password)


def _verify_django_pbkdf2_sha256(plain_password: str, encoded_hash: str) -> bool:
    """Verify legacy Django `pbkdf2_sha256$<iters>$<salt>$<b64_digest>` hashes."""
    parts = encoded_hash.split("$", 3)
    if len(parts) != 4:
        return False
    algorithm, iterations_str, salt, expected_b64 = parts
    if algorithm != "pbkdf2_sha256" or not salt or not expected_b64:
        return False
    try:
        iterations = int(iterations_str)
    except ValueError:
        return False
    if iterations <= 0:
        return False

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        plain_password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    computed_b64 = base64.b64encode(derived).decode("ascii")
    return hmac.compare_digest(computed_b64, expected_b64)


def verify_password(plain_password: str, encoded_hash: str | None) -> PasswordVerifyResult:
    """Verify a password against either Argon2 or legacy Django PBKDF2-SHA256.

    When a legacy PBKDF2-SHA256 hash succeeds, `needs_rehash=True` is returned so
    callers can transparently re-hash with Argon2 and persist the upgraded hash.
    """
    if not plain_password or not encoded_hash:
        return PasswordVerifyResult(valid=False, needs_rehash=False)

    if encoded_hash.startswith("$argon2"):
        try:
            _ARGON2_HASHER.verify(encoded_hash, plain_password)
        except (VerifyMismatchError, VerificationError, InvalidHashError):
            return PasswordVerifyResult(valid=False, needs_rehash=False)
        return PasswordVerifyResult(
            valid=True,
            needs_rehash=_ARGON2_HASHER.check_needs_rehash(encoded_hash),
        )

    if encoded_hash.startswith("pbkdf2_sha256$"):
        valid = _verify_django_pbkdf2_sha256(plain_password, encoded_hash)
        return PasswordVerifyResult(valid=valid, needs_rehash=valid)

    return PasswordVerifyResult(valid=False, needs_rehash=False)


def create_access_token(
    subject: str | UUID,
    *,
    secret_key: str | None = None,
    algorithm: str | None = None,
    expires_delta: timedelta | None = None,
    issuer: str | None = None,
    audience: str | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Mint a signed JWT access token."""
    settings = get_settings()
    key = secret_key or settings.SECRET_KEY
    alg = algorithm or settings.HOPRO_JWT_ALG
    ttl = expires_delta or timedelta(seconds=settings.HOPRO_JWT_TTL_SECONDS)
    now = datetime.now(UTC)

    payload: dict[str, Any] = dict(extra_claims or {})
    payload.update(
        {
            "sub": str(subject),
            "user_id": str(subject),
            "iat": now,
            "exp": now + ttl,
        }
    )
    if issuer:
        payload["iss"] = issuer
    if audience:
        payload["aud"] = audience

    return jwt.encode(payload, key, algorithm=alg)


def decode_access_token(
    token: str,
    *,
    secret_key: str | None = None,
    algorithms: list[str] | None = None,
    issuer: str | None = None,
    audience: str | None = None,
) -> dict[str, Any]:
    """Decode and validate a signed JWT access token."""
    settings = get_settings()
    key = secret_key or settings.SECRET_KEY
    algs = algorithms or [settings.HOPRO_JWT_ALG]
    decode_kwargs: dict[str, Any] = {"algorithms": algs}
    if issuer:
        decode_kwargs["issuer"] = issuer
    if audience:
        decode_kwargs["audience"] = audience
    else:
        decode_kwargs["options"] = {"verify_aud": False}

    try:
        return jwt.decode(token, key, **decode_kwargs)
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpiredError("Token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenInvalidError("Invalid authentication token.") from exc


def generate_csrf_token() -> str:
    """Generate a high-entropy double-submit CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(cookie_token: str | None, header_token: str | None) -> bool:
    """Verify double-submit CSRF tokens using constant-time comparison."""
    if not cookie_token or not header_token:
        return False
    return hmac.compare_digest(cookie_token.strip(), header_token.strip())


def verify_internal_token(provided_token: str | None, expected_token: str | None) -> bool:
    """Constant-time check for internal service-to-service API tokens."""
    if not provided_token or not expected_token:
        return False
    return hmac.compare_digest(provided_token.strip(), expected_token.strip())


def _b64_sign(value: str, secret_key: str, salt: str) -> str:
    """Create a URL-safe HMAC-SHA256 signature."""
    mac = hmac.new(
        f"{salt}:{secret_key}".encode(),
        value.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(mac).rstrip(b"=").decode("ascii")


def sign_participant_id(participant_id: str, secret_key: str | None = None) -> str:
    """Sign a lobby participant UUID cleanly without Django's signing module."""
    key = secret_key or get_settings().SECRET_KEY
    sig = _b64_sign(participant_id, key, salt="core.lobby.participant")
    return f"{participant_id}:{sig}"


def unsign_participant_id(signed_value: str, secret_key: str | None = None) -> UUID:
    """Verify and extract a signed lobby participant UUID."""
    if ":" not in signed_value:
        raise ValueError("Invalid participant credential.")
    participant_id, sig = signed_value.rsplit(":", 1)
    key = secret_key or get_settings().SECRET_KEY
    expected = _b64_sign(participant_id, key, salt="core.lobby.participant")
    if not hmac.compare_digest(sig, expected):
        raise ValueError("Invalid participant credential.")
    return UUID(participant_id)
