"""Structured JSON logging with speech/transcript and credential scrubbing."""

import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

SENSITIVE_FIELD_NAMES = frozenset(
    {
        "password",
        "new_password",
        "old_password",
        "secret",
        "client_secret",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "authorization",
        "cookie",
        "raw_text",
        "final_text",
        "transcript",
        "transcript_text",
        "nbest_hypotheses",
        "speech",
        "utterance",
        "audio_base64",
    }
)

_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_PBKDF2_RE = re.compile(r"pbkdf2_sha256\$\d+\$[^$\s]+\$[^\s]+")
_ARGON2_RE = re.compile(r"\$argon2(?:id|i|d)\$[^\s]+")


def scrub_text(value: str) -> str:
    """Redact inline bearer tokens and password hashes from log strings."""
    redacted = _BEARER_RE.sub(r"\1[REDACTED]", value)
    redacted = _PBKDF2_RE.sub("[REDACTED_HASH]", redacted)
    redacted = _ARGON2_RE.sub("[REDACTED_HASH]", redacted)
    return redacted


def scrub_sensitive_data(data: Any) -> Any:
    """Recursively scrub transcript/speech and secret fields from structured objects."""
    if isinstance(data, dict):
        cleaned: dict[str, Any] = {}
        for key, value in data.items():
            if str(key).lower() in SENSITIVE_FIELD_NAMES:
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = scrub_sensitive_data(value)
        return cleaned
    if isinstance(data, list):
        return [scrub_sensitive_data(item) for item in data]
    if isinstance(data, tuple):
        return tuple(scrub_sensitive_data(item) for item in data)
    if isinstance(data, str):
        return scrub_text(data)
    return data


class TranscriptScrubberFilter(logging.Filter):
    """Filter that scrubs transcript text and credentials before log formatting."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = scrub_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = scrub_sensitive_data(record.args)
            elif isinstance(record.args, tuple):
                record.args = tuple(scrub_sensitive_data(arg) for arg in record.args)
        for attr in ("payload", "extra_data", "context"):
            if hasattr(record, attr):
                setattr(record, attr, scrub_sensitive_data(getattr(record, attr)))
        return True


class SilenceExpected401Filter(logging.Filter):
    """Suppress noisy access logs for expected anonymous probes to `/users/me/`."""

    def __init__(self, silenced_paths: tuple[str, ...] = ("/api/v1.0/users/me/",)) -> None:
        super().__init__()
        self.silenced_paths = silenced_paths

    def filter(self, record: logging.LogRecord) -> bool:
        status_code = getattr(record, "status_code", None)
        path = getattr(record, "path", None)
        if status_code == 401 and path in self.silenced_paths:
            return False
        return True


class JsonLogFormatter(logging.Formatter):
    """Emit structured single-line JSON log records."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": scrub_text(record.getMessage()),
        }
        for key in ("request_id", "method", "path", "status_code", "user_id", "extra_data"):
            if hasattr(record, key):
                payload[key] = scrub_sensitive_data(getattr(record, key))
        if record.exc_info:
            payload["exception"] = scrub_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with structured JSON formatting and scrubbing filters."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())
    handler.addFilter(TranscriptScrubberFilter())
    handler.addFilter(SilenceExpected401Filter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))
