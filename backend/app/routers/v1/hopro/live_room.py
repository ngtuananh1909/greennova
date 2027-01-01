"""HopRo consent gate, LiveKit join, recording lifecycle, and segment conclusion endpoints."""

import hashlib
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_db, get_redis, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import (
    build_hopro_livekit_credentials,
    check_meeting_content_access,
    get_hopro_user,
    resolve_meeting_by_ref,
)
from app.models.core import User
from app.models.hopro import (
    ConclusionSegmentLink,
    ConsentPurpose,
    ConsentRecord,
    HoproMeeting,
    HoproPipelineJob,
    MeetingConclusion,
    MeetingMode,
    MeetingParticipant,
    MeetingStatus,
    MeetingTermOverride,
    PipelineJobStatus,
    RetentionPolicy,
    TerminologyEntry,
    TranscriptSegment,
    VoiceProfileGroup,
)
from app.services.hopro_audit import log_hopro_event
from app.services.hopro_domain import broadcast_meeting_event, expand_terms_for_speaker
from app.workers.tasks.post_meeting import run_post_meeting_pipeline

router = APIRouter(tags=["hopro-live-room"])


class MeetingConsentIn(BaseModel):
    granted: bool
    consent_version: str = Field(default="v1.0", max_length=64)


class MeetingJoinIn(BaseModel):
    is_remote_playback_device: bool = False


class SegmentConclusionIn(BaseModel):
    content: str = Field(min_length=1)
    assignee_id: uuid.UUID | None = None
    due_date: date | None = None


async def _require_secretary_or_chair(
    db: AsyncSession, user: User, meeting_id: str
) -> HoproMeeting:
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only the assigned Secretary or Chair may control meeting recording.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return meeting


@router.post(
    "/meetings/{meeting_id}/consent/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def grant_meeting_recording_consent(
    meeting_id: str,
    payload: MeetingConsentIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Record explicit per-meeting recording consent (BR-007)."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)
    if payload.granted is not True:
        raise HoproAPIException(
            code="CONSENT_DECLINED",
            message="Recording consent must be explicitly granted to enter.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    now = datetime.now(UTC)
    text_hash = hashlib.sha256(
        f"{ConsentPurpose.MEETING_RECORDING.value}:{meeting.id}:{payload.consent_version}".encode()
    ).hexdigest()

    participant = (
        await db.execute(
            select(MeetingParticipant).where(
                MeetingParticipant.meeting_id == meeting.id,
                MeetingParticipant.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if participant is None:
        participant = MeetingParticipant(meeting_id=meeting.id, user_id=user.id)
        db.add(participant)
    participant.has_consented = True
    participant.consented_at = now

    db.add(
        ConsentRecord(
            user_id=user.id,
            meeting_id=meeting.id,
            purpose=ConsentPurpose.MEETING_RECORDING.value,
            consent_version=payload.consent_version,
            consent_text_hash=text_hash,
            granted_at=now,
        )
    )
    await log_hopro_event(
        db,
        "meeting.consent.granted",
        actor_user_id=user.id,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
    )
    return {"has_consented": True, "consented_at": now.isoformat()}


@router.post("/meetings/{meeting_id}/join/", dependencies=[Depends(verify_csrf)])
async def join_hopro_meeting(
    meeting_id: str,
    payload: MeetingJoinIn | None = None,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Consent-gated LiveKit join returning speaker-specific expanded terms."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)

    if meeting.status == MeetingStatus.CANCELLED.value:
        raise HoproAPIException(
            code="MEETING_CANCELLED",
            message="Cuộc họp đã bị hủy.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if meeting.room and meeting.room.is_encrypted:
        raise HoproAPIException(
            code="E2EE_INCOMPATIBLE",
            message="Không thể ghi âm và gỡ băng khi phòng bật mã hóa đầu cuối (E2EE).",
            status_code=status.HTTP_409_CONFLICT,
        )

    participant = (
        await db.execute(
            select(MeetingParticipant).where(
                MeetingParticipant.meeting_id == meeting.id,
                MeetingParticipant.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    has_active_consent = (
        await db.execute(
            select(ConsentRecord.id).where(
                ConsentRecord.user_id == user.id,
                ConsentRecord.meeting_id == meeting.id,
                ConsentRecord.purpose == ConsentPurpose.MEETING_RECORDING.value,
                ConsentRecord.withdrawn_at.is_(None),
            )
        )
    ).scalar_one_or_none()

    if participant is None or not participant.has_consented or has_active_consent is None:
        raise HoproAPIException(
            code="RECORDING_CONSENT_REQUIRED",
            message="Cần đồng ý ghi âm cuộc họp trước khi tham gia.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    is_remote = bool(payload.is_remote_playback_device) if payload else False
    if meeting.mode in (MeetingMode.IN_ROOM.value, MeetingMode.HYBRID.value) and is_remote:
        await db.execute(
            update(MeetingParticipant)
            .where(
                MeetingParticipant.meeting_id == meeting.id,
                MeetingParticipant.id != participant.id,
            )
            .values(is_remote_playback_device=False)
        )
        participant.is_remote_playback_device = True

    active_groups = set(
        (
            await db.execute(
                select(VoiceProfileGroup.group_id).where(
                    VoiceProfileGroup.user_id == user.id,
                    VoiceProfileGroup.probability >= 0.6,
                )
            )
        )
        .scalars()
        .all()
    )
    global_terms = list(
        (
            await db.execute(
                select(TerminologyEntry).where(TerminologyEntry.deleted_at.is_(None))
            )
        )
        .scalars()
        .all()
    )
    overrides = list(
        (
            await db.execute(
                select(MeetingTermOverride).where(MeetingTermOverride.meeting_id == meeting.id)
            )
        )
        .scalars()
        .all()
    )
    expanded_terms = expand_terms_for_speaker(
        active_groups=active_groups,
        global_entries=global_terms,
        meeting_overrides=overrides,
    )
    lk = build_hopro_livekit_credentials(meeting, user, settings)
    await log_hopro_event(
        db,
        "meeting.joined",
        actor_user_id=user.id,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
        expanded_term_count=len(expanded_terms),
    )
    return {
        "livekit_url": lk["url"],
        "token": lk["token"],
        "room_id": lk["room"],
        "room_slug": meeting.room.slug if meeting.room else None,
        "expanded_term_count": len(expanded_terms),
        "expanded_terms": expanded_terms,
        "meeting_status": meeting.status,
        "late_join": meeting.status == MeetingStatus.LIVE.value,
        "is_remote_playback_device": participant.is_remote_playback_device,
    }


@router.post("/meetings/{meeting_id}/start/", dependencies=[Depends(verify_csrf)])
async def start_meeting_recording(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict[str, str]:
    meeting = await _require_secretary_or_chair(db, user, meeting_id)
    if meeting.room and meeting.room.is_encrypted:
        raise HoproAPIException(
            code="E2EE_INCOMPATIBLE",
            message="Server-side recording is incompatible with E2EE rooms.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if meeting.status not in (MeetingStatus.SCHEDULED.value, MeetingStatus.PAUSED.value):
        raise HoproAPIException(
            code="INVALID_TRANSITION",
            message=f"Cannot start recording from status '{meeting.status}'.",
            status_code=status.HTTP_409_CONFLICT,
        )

    policy = (await db.execute(select(RetentionPolicy).limit(1))).scalar_one_or_none()
    retention_days = meeting.retention_days or (policy.default_retention_days if policy else 7)
    meeting.status = MeetingStatus.LIVE.value
    if not meeting.audio_delete_at:
        meeting.audio_delete_at = datetime.now(UTC) + timedelta(days=retention_days)

    await log_hopro_event(
        db,
        "meeting.recording.started",
        actor_user_id=user.id,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
    )
    payload = {
        "status": meeting.status,
        "audio_delete_at": meeting.audio_delete_at.isoformat(),
    }
    await broadcast_meeting_event(redis, str(meeting.id), "status", payload)
    return payload


@router.post("/meetings/{meeting_id}/pause/", dependencies=[Depends(verify_csrf)])
async def pause_meeting_recording(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict[str, str]:
    meeting = await _require_secretary_or_chair(db, user, meeting_id)
    if meeting.status != MeetingStatus.LIVE.value:
        raise HoproAPIException(
            code="INVALID_TRANSITION",
            message="Meeting must be live to pause recording.",
            status_code=status.HTTP_409_CONFLICT,
        )
    meeting.status = MeetingStatus.PAUSED.value
    await db.commit()
    await broadcast_meeting_event(redis, str(meeting.id), "status", {"status": meeting.status})
    return {"status": meeting.status}


@router.post("/meetings/{meeting_id}/resume/", dependencies=[Depends(verify_csrf)])
async def resume_meeting_recording(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict[str, str]:
    meeting = await _require_secretary_or_chair(db, user, meeting_id)
    if meeting.status != MeetingStatus.PAUSED.value:
        raise HoproAPIException(
            code="INVALID_TRANSITION",
            message="Meeting must be paused to resume recording.",
            status_code=status.HTTP_409_CONFLICT,
        )
    meeting.status = MeetingStatus.LIVE.value
    await db.commit()
    await broadcast_meeting_event(redis, str(meeting.id), "status", {"status": meeting.status})
    return {"status": meeting.status}


@router.post(
    "/meetings/{meeting_id}/end/",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(verify_csrf)],
)
async def end_meeting_recording(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """End live recording, create `hopro_pipeline_jobs` row, and enqueue Celery task."""
    meeting = await _require_secretary_or_chair(db, user, meeting_id)
    if meeting.status not in (MeetingStatus.LIVE.value, MeetingStatus.PAUSED.value):
        raise HoproAPIException(
            code="INVALID_TRANSITION",
            message="Meeting must be live or paused to end recording.",
            status_code=status.HTTP_409_CONFLICT,
        )

    meeting.status = MeetingStatus.PROCESSING.value
    job = HoproPipelineJob(
        meeting_id=meeting.id,
        job_type="post_meeting",
        status=PipelineJobStatus.QUEUED.value,
        current_step="queued",
        progress_pct=0,
    )
    db.add(job)
    await db.flush()
    await log_hopro_event(
        db,
        "meeting.recording.ended",
        actor_user_id=user.id,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
        job_id=str(job.id),
    )

    if settings.CELERY_ENABLED:
        run_post_meeting_pipeline.delay(str(meeting.id), str(job.id))

    await broadcast_meeting_event(
        redis,
        str(meeting.id),
        "status",
        {"status": meeting.status, "job_id": str(job.id)},
    )
    return {"status": MeetingStatus.PROCESSING.value, "job_id": str(job.id)}


@router.post(
    "/segments/{segment_id}/conclusion/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_segment_conclusion(
    segment_id: uuid.UUID,
    payload: SegmentConclusionIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict[str, Any]:
    """Mark a live segment as an official conclusion and persist `hopro_ket_luan_segments`."""
    stmt = (
        select(TranscriptSegment)
        .options(selectinload(TranscriptSegment.meeting))
        .where(TranscriptSegment.id == segment_id)
    )
    segment = (await db.execute(stmt)).scalar_one_or_none()
    if segment is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Transcript segment not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    meeting = segment.meeting
    await check_meeting_content_access(db, user, meeting)
    if meeting.secretary_id != user.id:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only the assigned Secretary may mark conclusions.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if payload.assignee_id is not None:
        assignee = (
            await db.execute(select(User.id).where(User.id == payload.assignee_id))
        ).scalar_one_or_none()
        if assignee is None:
            raise HoproAPIException(
                code="NOT_FOUND",
                message="Assignee user not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    order_index = int(
        (
            await db.execute(
                select(func.count(MeetingConclusion.id)).where(
                    MeetingConclusion.meeting_id == meeting.id
                )
            )
        ).scalar_one()
    ) + 1
    conclusion = MeetingConclusion(
        meeting_id=meeting.id,
        content=payload.content.strip(),
        assignee_id=payload.assignee_id,
        due_date=payload.due_date,
        source_segment_ids=[str(segment.id)],
        created_by_id=user.id,
        order_index=order_index,
    )
    db.add(conclusion)
    await db.flush()
    db.add(ConclusionSegmentLink(conclusion_id=conclusion.id, segment_id=segment.id))
    await db.commit()

    out = {
        "id": str(conclusion.id),
        "content": conclusion.content,
        "assignee_id": str(conclusion.assignee_id) if conclusion.assignee_id else None,
        "due_date": conclusion.due_date.isoformat() if conclusion.due_date else None,
        "source_segment_ids": conclusion.source_segment_ids,
        "order_index": conclusion.order_index,
    }
    await broadcast_meeting_event(redis, str(meeting.id), "conclusion", out)
    return out
