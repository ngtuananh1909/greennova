"""Tests for legacy Django PBKDF2 + Argon2 verification, PyJWT, CSRF, and log scrubbing."""

import base64
import hashlib
from datetime import timedelta

import pytest

from app.core.logging import scrub_sensitive_data
from app.core.security import (
    TokenExpiredError,
    create_access_token,
    decode_access_token,
    generate_csrf_token,
    hash_password,
    sign_participant_id,
    unsign_participant_id,
    verify_csrf_token,
    verify_internal_token,
    verify_password,
)


def _make_django_pbkdf2_sha256(
    password: str, salt: str = "testsalt", iterations: int = 1000
) -> str:
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        iterations,
    )
    b64 = base64.b64encode(derived).decode("ascii")
    return f"pbkdf2_sha256${iterations}${salt}${b64}"


def test_django_pbkdf2_sha256_verifies_and_flags_rehash() -> None:
    legacy_hash = _make_django_pbkdf2_sha256("CorrectHorseBatteryStaple")

    ok = verify_password("CorrectHorseBatteryStaple", legacy_hash)
    assert ok.valid is True
    assert ok.needs_rehash is True

    bad = verify_password("WrongPassword", legacy_hash)
    assert bad.valid is False
    assert bad.needs_rehash is False


def test_argon2_hash_and_verify() -> None:
    encoded = hash_password("SecurePass123!")
    assert encoded.startswith("$argon2")

    ok = verify_password("SecurePass123!", encoded)
    assert ok.valid is True
    assert ok.needs_rehash is False

    bad = verify_password("WrongPass!", encoded)
    assert bad.valid is False


def test_jwt_create_decode_and_expiry() -> None:
    secret = "super-secret-jwt-key-minimum-32-bytes"
    token = create_access_token("user-123", secret_key=secret, extra_claims={"role": "chair"})
    claims = decode_access_token(token, secret_key=secret)
    assert claims["sub"] == "user-123"
    assert claims["role"] == "chair"

    expired = create_access_token(
        "user-123",
        secret_key=secret,
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(TokenExpiredError):
        decode_access_token(expired, secret_key=secret)


def test_csrf_and_internal_token_checks() -> None:
    token = generate_csrf_token()
    assert verify_csrf_token(token, token) is True
    assert verify_csrf_token(token, "tampered") is False
    assert verify_csrf_token(None, token) is False

    assert verify_internal_token("abc123", "abc123") is True
    assert verify_internal_token("abc123", "xyz789") is False
    assert verify_internal_token("", "") is False


def test_participant_id_signing_roundtrip() -> None:
    pid = "12345678-1234-5678-1234-567812345678"
    signed = sign_participant_id(pid, secret_key="signing-secret")
    assert str(unsign_participant_id(signed, secret_key="signing-secret")) == pid

    with pytest.raises(ValueError):
        unsign_participant_id(signed + "tamper", secret_key="signing-secret")


def test_transcript_scrubber_redacts_speech_and_secrets() -> None:
    scrubbed = scrub_sensitive_data(
        {
            "meeting_id": "m-1",
            "raw_text": "Confidential speech content",
            "final_text": "Confidential minutes",
            "password": "my-password",
            "nested": {"nbest_hypotheses": ["a", "b"], "status": "ok"},
        }
    )
    assert scrubbed["meeting_id"] == "m-1"
    assert scrubbed["raw_text"] == "[REDACTED]"
    assert scrubbed["final_text"] == "[REDACTED]"
    assert scrubbed["password"] == "[REDACTED]"
    assert scrubbed["nested"]["nbest_hypotheses"] == "[REDACTED]"
    assert scrubbed["nested"]["status"] == "ok"
