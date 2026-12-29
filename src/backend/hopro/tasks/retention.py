"""Hourly encrypted audio deletion task independent of minutes status (SPEC-E08)."""

from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone

from core.tasks._task import task

from hopro.audit import log_hopro_event
from hopro.models import (
    AudioDeletionAudit,
    AudioStatus,
    DeletionOutcome,
    MeetingAudio,
    TranscriptSegment,
)


@task
def purge_expired_audio() -> dict:
    """Delete expired MeetingAudio files from storage regardless of minutes signing."""
    now = timezone.now()
    expired_items = list(
        MeetingAudio.objects.filter(
            status=AudioStatus.ACTIVE,
            delete_at__lte=now,
        ).order_by("delete_at")
    )

    deleted_count = 0
    failed_count = 0

    for audio in expired_items:
        try:
            default_storage.delete(audio.file_key)
        except Exception as exc:  # noqa: BLE001
            failed_count += 1
            AudioDeletionAudit.objects.create(
                meeting_id=audio.meeting_id,
                audio_id=audio.id,
                file_key=audio.file_key,
                scheduled_delete_at=audio.delete_at,
                executed_at=now,
                outcome=DeletionOutcome.FAILED,
                error_code=type(exc).__name__,
            )
            log_hopro_event(
                "audio.purge.failed",
                target_id=audio.id,
                outcome="failure",
                error_code=type(exc).__name__,
            )
            continue

        with transaction.atomic():
            audio.status = AudioStatus.DELETED
            audio.deleted_at = now
            audio.save(update_fields=["status", "deleted_at"])
            TranscriptSegment.objects.filter(audio_ref=audio).update(audio_ref=None)
            AudioDeletionAudit.objects.create(
                meeting_id=audio.meeting_id,
                audio_id=audio.id,
                file_key=audio.file_key,
                scheduled_delete_at=audio.delete_at,
                executed_at=now,
                outcome=DeletionOutcome.DELETED,
                error_code="",
            )
        deleted_count += 1
        log_hopro_event(
            "audio.purge.deleted",
            target_id=audio.id,
            meeting_id=audio.meeting_id,
        )

    return {"deleted": deleted_count, "failed": failed_count}
