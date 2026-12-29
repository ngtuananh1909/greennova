"""Content-free structured audit logging for HopRo (NFR-008 & NFR-016)."""

import logging
from typing import Any

logger = logging.getLogger("hopro")

# Keys that must never appear in audit extras to protect speech/transcript privacy.
_FORBIDDEN_AUDIT_KEYS = frozenset(
    {
        "raw_text",
        "final_text",
        "transcript",
        "speech",
        "audio",
        "audio_bytes",
        "content_json",
        "minutes_body",
        "password",
        "temp_password",
        "heard_syllables",
    }
)


def log_hopro_event(
    event_code: str,
    *,
    actor_id: Any = None,
    target_id: Any = None,
    outcome: str = "success",
    **metadata: Any,
) -> None:
    """Emit a strictly content-free audit event with opaque identifiers only."""
    safe_meta = {
        key: value
        for key, value in metadata.items()
        if key not in _FORBIDDEN_AUDIT_KEYS
    }
    logger.info(
        "hopro_audit event=%s outcome=%s actor_id=%s target_id=%s meta=%s",
        event_code,
        outcome,
        str(actor_id) if actor_id else "-",
        str(target_id) if target_id else "-",
        safe_meta,
    )
