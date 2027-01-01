"""15-minute Beat task escalating expired speaker pending words to Secretary."""

from datetime import UTC, datetime

from sqlalchemy import update

from app.models.hopro import MarkedWord, MarkedWordStatus
from app.services.hopro_audit import log_hopro_event_sync
from app.workers.celery_app import celery_app
from app.workers.db_sync import get_sync_session


@celery_app.task(name="app.workers.tasks.escalation.escalate_expired_pending_words")
def escalate_expired_pending_words() -> int:
    """Escalate pending speaker words past 24h TTL to the Secretary queue."""
    now = datetime.now(UTC)
    with get_sync_session() as db:
        result = db.execute(
            update(MarkedWord)
            .where(
                MarkedWord.assigned_to_speaker.is_(True),
                MarkedWord.status == MarkedWordStatus.UNCERTAIN.value,
                MarkedWord.expires_at <= now,
            )
            .values(assigned_to_speaker=False)
        )
        updated = int(result.rowcount or 0)
        if updated > 0:
            log_hopro_event_sync(
                db,
                "pending_words.escalated",
                target_type="marked_word",
                count=updated,
            )
        db.commit()
    return updated
