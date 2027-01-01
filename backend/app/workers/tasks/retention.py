"""Hourly encrypted audio deletion task independent of minutes signing status."""

from datetime import UTC, datetime

from sqlalchemy import select, update

from app.core.config import get_settings
from app.models.hopro import (
    AudioDeletionAudit,
    AudioStatus,
    DeletionOutcome,
    MeetingAudio,
    TranscriptSegment,
)
from app.services.hopro_audit import log_hopro_event_sync
from app.services.s3 import S3StorageService
from app.workers.celery_app import celery_app
from app.workers.db_sync import get_sync_session


@celery_app.task(name="app.workers.tasks.retention.purge_expired_audio")
def purge_expired_audio() -> dict[str, int]:
    """Delete expired MeetingAudio files from S3/Garage regardless of minutes signing."""
    now = datetime.now(UTC)
    settings = get_settings()
    s3 = S3StorageService(settings)
    s3_client = s3.build_client(override_domain=False) if settings.AWS_S3_ACCESS_KEY_ID else None

    deleted_count = 0
    failed_count = 0

    with get_sync_session() as db:
        expired_items = (
            db.execute(
                select(MeetingAudio)
                .where(
                    MeetingAudio.status == AudioStatus.ACTIVE.value,
                    MeetingAudio.delete_at <= now,
                )
                .order_by(MeetingAudio.delete_at)
            )
            .scalars()
            .all()
        )

        for audio in expired_items:
            try:
                if s3_client is not None:
                    s3_client.delete_object(
                        Bucket=settings.AWS_STORAGE_BUCKET_NAME,
                        Key=audio.file_key,
                    )
            except Exception as exc:
                failed_count += 1
                db.add(
                    AudioDeletionAudit(
                        meeting_id=audio.meeting_id,
                        audio_id=audio.id,
                        file_key=audio.file_key,
                        scheduled_delete_at=audio.delete_at,
                        executed_at=now,
                        outcome=DeletionOutcome.FAILED.value,
                        error_code=type(exc).__name__,
                    )
                )
                log_hopro_event_sync(
                    db,
                    "audio.purge.failed",
                    target_type="audio",
                    target_id=audio.id,
                    error_code=type(exc).__name__,
                )
                db.commit()
                continue

            audio.status = AudioStatus.DELETED.value
            audio.deleted_at = now
            db.execute(
                update(TranscriptSegment)
                .where(TranscriptSegment.audio_ref_id == audio.id)
                .values(audio_ref_id=None)
            )
            db.add(
                AudioDeletionAudit(
                    meeting_id=audio.meeting_id,
                    audio_id=audio.id,
                    file_key=audio.file_key,
                    scheduled_delete_at=audio.delete_at,
                    executed_at=now,
                    outcome=DeletionOutcome.DELETED.value,
                    error_code="",
                )
            )
            log_hopro_event_sync(
                db,
                "audio.purge.deleted",
                target_type="audio",
                target_id=audio.id,
                meeting_id=str(audio.meeting_id),
            )
            db.commit()
            deleted_count += 1

    return {"deleted": deleted_count, "failed": failed_count}
