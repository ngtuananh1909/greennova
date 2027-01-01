"""Immutable content-free security audit logger backed by `hopro_audit_logs`."""

import hashlib
import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.logging import scrub_sensitive_data
from app.models.hopro import HoproAuditLog

logger = logging.getLogger("hopro.audit")


def hash_ip(ip_address: str | None) -> str:
    """Return SHA-256 hex digest of client IP or empty string (zero raw IP PII)."""
    if not ip_address:
        return ""
    return hashlib.sha256(ip_address.strip().encode("utf-8")).hexdigest()


def _normalize_uuid(value: UUID | str | None) -> UUID | None:
    if value is None:
        return None
    if isinstance(value, UUID):
        return value
    try:
        return UUID(str(value))
    except ValueError:
        return None


async def log_hopro_event(
    db: AsyncSession,
    event_type: str,
    *,
    actor_user_id: UUID | str | None = None,
    target_type: str = "hopro",
    target_id: UUID | str | None = None,
    ip_address: str | None = None,
    commit: bool = False,
    **metadata: Any,
) -> HoproAuditLog:
    """Persist an immutable content-free audit row to `hopro_audit_logs`."""
    safe_meta = scrub_sensitive_data(metadata) if metadata else {}
    row = HoproAuditLog(
        event_type=event_type[:64],
        actor_user_id=_normalize_uuid(actor_user_id),
        target_type=target_type[:64],
        target_id=_normalize_uuid(target_id),
        ip_hash=hash_ip(ip_address),
        metadata_json=safe_meta,
    )
    db.add(row)
    if commit:
        await db.commit()
    logger.info(
        "hopro_audit event=%s target_type=%s target_id=%s",
        event_type,
        target_type,
        target_id,
        extra={"extra_data": safe_meta},
    )
    return row


def log_hopro_event_sync(
    session: Session,
    event_type: str,
    *,
    actor_user_id: UUID | str | None = None,
    target_type: str = "hopro",
    target_id: UUID | str | None = None,
    ip_address: str | None = None,
    **metadata: Any,
) -> HoproAuditLog:
    """Synchronous variant of `log_hopro_event` for Celery workers."""
    safe_meta = scrub_sensitive_data(metadata) if metadata else {}
    row = HoproAuditLog(
        event_type=event_type[:64],
        actor_user_id=_normalize_uuid(actor_user_id),
        target_type=target_type[:64],
        target_id=_normalize_uuid(target_id),
        ip_hash=hash_ip(ip_address),
        metadata_json=safe_meta,
    )
    session.add(row)
    logger.info(
        "hopro_audit event=%s target_type=%s target_id=%s",
        event_type,
        target_type,
        target_id,
        extra={"extra_data": safe_meta},
    )
    return row
