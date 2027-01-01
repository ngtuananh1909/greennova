"""HopRo meeting minutes workflow, immutable revisions, DOCX/PDF export, and audio snippets."""

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_db, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import (
    check_meeting_content_access,
    get_hopro_user,
    resolve_meeting_by_ref,
)
from app.models.core import User
from app.models.hopro import (
    AudioStatus,
    ChangeActor,
    HoproMeeting,
    HoproRole,
    MarkedWord,
    MarkedWordStatus,
    MeetingAudio,
    MeetingConclusion,
    MeetingMinutes,
    MeetingMinutesRevision,
    MeetingParticipant,
    MeetingStatus,
    MinutesStatus,
    TranscriptSegment,
)
from app.services.hopro_audit import log_hopro_event
from app.services.hopro_constants import AI_DRAFT_WATERMARK
from app.services.hopro_domain import (
    cross_check_minutes,
    render_minutes_docx,
    render_minutes_pdf,
)
from app.services.s3 import S3StorageService
from app.workers.tasks.post_meeting import generate_draft_minutes_for_meeting

router = APIRouter(tags=["hopro-minutes"])


class LLMGuessDecisionIn(BaseModel):
    word_id: uuid.UUID
    action: str = Field(pattern="^(approve|reject)$")
    replacement_word: str = ""


class MinutesPatchIn(BaseModel):
    version: int | None = None
    content_json: dict[str, Any] | None = None
    llm_guess_decisions: list[LLMGuessDecisionIn] = Field(default_factory=list)
    change_reason: str = ""


class MinutesReturnIn(BaseModel):
    reason: str = ""


def _hash_content(content_json: dict[str, Any]) -> str:
    canonical = json.dumps(content_json, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _record_revision(
    db: AsyncSession,
    minutes: MeetingMinutes,
    *,
    actor_id: uuid.UUID | None,
    change_reason: str,
) -> None:
    db.add(
        MeetingMinutesRevision(
            minutes_id=minutes.id,
            version=minutes.version,
            status=minutes.status,
            content_json=dict(minutes.content_json or {}),
            content_sha256=minutes.content_sha256 or _hash_content(minutes.content_json or {}),
            changed_by=actor_id,
            change_reason=change_reason,
        )
    )


def _serialize_minutes(minutes: MeetingMinutes) -> dict[str, Any]:
    meeting = getattr(minutes, "meeting", None)
    return {
        "id": str(minutes.id),
        "meeting_id": str(minutes.meeting_id),
        "meeting_title": meeting.title if meeting else None,
        "scheduled_at": meeting.scheduled_at.isoformat() if meeting else None,
        "template_id": str(minutes.template_id) if minutes.template_id else None,
        "status": minutes.status,
        "version": minutes.version,
        "has_watermark": minutes.has_watermark,
        "watermark_text": AI_DRAFT_WATERMARK if minutes.has_watermark else None,
        "content_json": minutes.content_json or {},
        "content_sha256": minutes.content_sha256,
        "approved_by": str(minutes.approved_by_id) if minutes.approved_by_id else None,
        "approved_at": minutes.approved_at.isoformat() if minutes.approved_at else None,
        "signed_by": str(minutes.signed_by_id) if minutes.signed_by_id else None,
        "signed_at": minutes.signed_at.isoformat() if minutes.signed_at else None,
        "return_reason": minutes.return_reason,
        "updated_at": minutes.updated_at.isoformat(),
    }


async def _load_minutes_for_user(
    db: AsyncSession, user: User, minutes_id: uuid.UUID
) -> MeetingMinutes:
    minutes = (
        await db.execute(
            select(MeetingMinutes)
            .options(selectinload(MeetingMinutes.meeting))
            .where(MeetingMinutes.id == minutes_id)
        )
    ).scalar_one_or_none()
    if minutes is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Minutes not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    await check_meeting_content_access(db, user, minutes.meeting)
    return minutes


@router.post(
    "/meetings/{meeting_id}/minutes/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_or_regenerate_minutes(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Generate or refresh draft minutes (requires Secretary or Chair)."""
    meeting = await resolve_meeting_by_ref(db, meeting_id, with_details=True)
    await check_meeting_content_access(db, user, meeting)
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only Secretary or Chair may generate meeting minutes.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    conc_count = len(
        (
            await db.execute(
                select(MeetingConclusion.id).where(MeetingConclusion.meeting_id == meeting.id)
            )
        )
        .scalars()
        .all()
    )
    seg_count = len(
        (
            await db.execute(
                select(TranscriptSegment.id).where(TranscriptSegment.meeting_id == meeting.id)
            )
        )
        .scalars()
        .all()
    )
    if conc_count == 0 and seg_count == 0:
        raise HoproAPIException(
            code="CONCLUSION_SOURCE_REQUIRED",
            message=(
                "At least one transcript segment or conclusion is required "
                "before drafting minutes."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    minutes = await generate_draft_minutes_for_meeting(db, meeting)
    await log_hopro_event(
        db,
        "minutes.draft_generated",
        actor_user_id=user.id,
        target_type="minutes",
        target_id=minutes.id,
        commit=True,
        meeting_id=str(meeting.id),
        version=minutes.version,
    )
    loaded = await _load_minutes_for_user(db, user, minutes.id)
    return _serialize_minutes(loaded)


@router.get("/minutes/")
async def list_minutes(
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List minutes for meetings the non-admin user participates in."""
    if user.hopro_profile and user.hopro_profile.role == HoproRole.ADMIN.value:
        raise HoproAPIException(
            code="ADMIN_CONTENT_ISOLATION",
            message="Admin accounts cannot read meeting content.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    participant_meeting_ids = select(MeetingParticipant.meeting_id).where(
        MeetingParticipant.user_id == user.id
    )
    stmt = (
        select(MeetingMinutes)
        .join(HoproMeeting, MeetingMinutes.meeting_id == HoproMeeting.id)
        .options(selectinload(MeetingMinutes.meeting))
        .where(
            (HoproMeeting.chair_id == user.id)
            | (HoproMeeting.secretary_id == user.id)
            | (HoproMeeting.created_by_id == user.id)
            | (HoproMeeting.id.in_(participant_meeting_ids))
        )
        .order_by(MeetingMinutes.updated_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return {"count": len(rows), "results": [_serialize_minutes(m) for m in rows]}


@router.get("/minutes/{minutes_id}/")
async def get_minutes_detail(
    minutes_id: uuid.UUID,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return full minutes detail plus unapproved LLM guess count and revisions."""
    minutes = await _load_minutes_for_user(db, user, minutes_id)
    llm_guesses = (
        await db.execute(
            select(MarkedWord)
            .join(TranscriptSegment, MarkedWord.segment_id == TranscriptSegment.id)
            .where(
                TranscriptSegment.meeting_id == minutes.meeting_id,
                MarkedWord.status == MarkedWordStatus.LLM_GUESS.value,
            )
        )
    ).scalars().all()
    revisions = (
        await db.execute(
            select(MeetingMinutesRevision)
            .where(MeetingMinutesRevision.minutes_id == minutes.id)
            .order_by(MeetingMinutesRevision.version.desc())
        )
    ).scalars().all()

    data = _serialize_minutes(minutes)
    data["unapproved_llm_guesses"] = [
        {
            "id": str(mw.id),
            "original_word": mw.original_word,
            "replacement_word": mw.replacement_word,
            "rationale": mw.rationale,
        }
        for mw in llm_guesses
    ]
    data["revisions"] = [
        {
            "id": str(rev.id),
            "version": rev.version,
            "status": rev.status,
            "content_sha256": rev.content_sha256,
            "change_reason": rev.change_reason,
            "created_at": rev.created_at.isoformat(),
        }
        for rev in revisions
    ]
    return data


@router.patch(
    "/minutes/{minutes_id}/",
    dependencies=[Depends(verify_csrf)],
)
async def patch_minutes(
    minutes_id: uuid.UUID,
    payload: MinutesPatchIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Update draft/returned minutes with optimistic locking and immutable revision log."""
    minutes = await _load_minutes_for_user(db, user, minutes_id)
    meeting = minutes.meeting
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only Secretary or Chair can edit meeting minutes.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if minutes.status == MinutesStatus.SIGNED.value:
        raise HoproAPIException(
            code="MINUTES_ALREADY_SIGNED",
            message="Signed minutes are immutable and cannot be modified.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if payload.version is not None and payload.version != minutes.version:
        raise HoproAPIException(
            code="VERSION_CONFLICT",
            message="Minutes have been updated by another user.",
            status_code=status.HTTP_409_CONFLICT,
            details={"expected_version": minutes.version, "provided_version": payload.version},
        )

    if payload.content_json is not None:
        minutes.content_json = dict(payload.content_json)

    for dec in payload.llm_guess_decisions:
        mw = (
            await db.execute(
                select(MarkedWord)
                .join(TranscriptSegment, MarkedWord.segment_id == TranscriptSegment.id)
                .options(selectinload(MarkedWord.segment))
                .where(
                    MarkedWord.id == dec.word_id,
                    TranscriptSegment.meeting_id == meeting.id,
                )
            )
        ).scalar_one_or_none()
        if mw is None:
            continue
        if dec.action == "approve":
            chosen = dec.replacement_word.strip() or mw.replacement_word or mw.original_word
            mw.replacement_word = chosen
            mw.status = MarkedWordStatus.CHANGED.value
            mw.changed_by = ChangeActor.SECRETARY.value
            if mw.original_word in mw.segment.final_text:
                mw.segment.final_text = mw.segment.final_text.replace(mw.original_word, chosen, 1)
        else:
            mw.replacement_word = mw.original_word
            mw.status = MarkedWordStatus.CHANGED.value
            mw.changed_by = ChangeActor.SECRETARY.value

    seg_texts = list(
        (
            await db.execute(
                select(TranscriptSegment.final_text).where(
                    TranscriptSegment.meeting_id == meeting.id
                )
            )
        )
        .scalars()
        .all()
    )
    updated_content = dict(minutes.content_json or {})
    updated_content["mismatches"] = cross_check_minutes(updated_content, seg_texts)
    minutes.content_json = updated_content
    minutes.version += 1
    minutes.content_sha256 = _hash_content(updated_content)
    if minutes.status == MinutesStatus.RETURNED.value:
        minutes.status = MinutesStatus.DRAFT.value

    _record_revision(
        db,
        minutes,
        actor_id=user.id,
        change_reason=payload.change_reason or "manual_edit",
    )
    await log_hopro_event(
        db,
        "minutes.updated",
        actor_user_id=user.id,
        target_type="minutes",
        target_id=minutes.id,
        commit=True,
        version=minutes.version,
    )
    return _serialize_minutes(minutes)


@router.post(
    "/minutes/{minutes_id}/approve/",
    dependencies=[Depends(verify_csrf)],
)
async def approve_minutes(
    minutes_id: uuid.UUID,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Approve minutes for Chair signing after verifying zero unapproved LLM guesses remain."""
    minutes = await _load_minutes_for_user(db, user, minutes_id)
    meeting = minutes.meeting
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only Secretary or Chair can approve minutes.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if minutes.status == MinutesStatus.SIGNED.value:
        raise HoproAPIException(
            code="MINUTES_ALREADY_SIGNED",
            message="Minutes are already signed.",
            status_code=status.HTTP_409_CONFLICT,
        )

    remaining_guesses = (
        await db.execute(
            select(MarkedWord.id)
            .join(TranscriptSegment, MarkedWord.segment_id == TranscriptSegment.id)
            .where(
                TranscriptSegment.meeting_id == meeting.id,
                MarkedWord.status == MarkedWordStatus.LLM_GUESS.value,
            )
        )
    ).scalars().all()
    if remaining_guesses:
        raise HoproAPIException(
            code="UNAPPROVED_LLM_GUESS_REMAINING",
            message="All LLM guesses must be reviewed before approving minutes.",
            status_code=status.HTTP_409_CONFLICT,
            details={"remaining_count": len(remaining_guesses)},
        )

    minutes.status = MinutesStatus.WAITING_SIGN.value
    minutes.approved_by_id = user.id
    minutes.approved_at = datetime.now(UTC)
    minutes.version += 1
    minutes.content_sha256 = _hash_content(minutes.content_json or {})
    _record_revision(db, minutes, actor_id=user.id, change_reason="approved_waiting_sign")
    await log_hopro_event(
        db,
        "minutes.approved",
        actor_user_id=user.id,
        target_type="minutes",
        target_id=minutes.id,
        commit=True,
        version=minutes.version,
    )
    return _serialize_minutes(minutes)


@router.post(
    "/minutes/{minutes_id}/sign/",
    dependencies=[Depends(verify_csrf)],
)
async def sign_minutes(
    minutes_id: uuid.UUID,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Chair digitally seals minutes, removes watermark, and freezes content SHA-256."""
    minutes = await _load_minutes_for_user(db, user, minutes_id)
    meeting = minutes.meeting
    if user.id != meeting.chair_id:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only the assigned Chair can sign meeting minutes.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if minutes.status == MinutesStatus.SIGNED.value:
        raise HoproAPIException(
            code="MINUTES_ALREADY_SIGNED",
            message="Minutes are already signed.",
            status_code=status.HTTP_409_CONFLICT,
        )

    remaining_guesses = (
        await db.execute(
            select(MarkedWord.id)
            .join(TranscriptSegment, MarkedWord.segment_id == TranscriptSegment.id)
            .where(
                TranscriptSegment.meeting_id == meeting.id,
                MarkedWord.status == MarkedWordStatus.LLM_GUESS.value,
            )
        )
    ).scalars().all()
    if remaining_guesses:
        raise HoproAPIException(
            code="UNAPPROVED_LLM_GUESS_REMAINING",
            message="All LLM guesses must be approved or rejected before signing.",
            status_code=status.HTTP_409_CONFLICT,
        )

    minutes.status = MinutesStatus.SIGNED.value
    minutes.has_watermark = False
    minutes.signed_by_id = user.id
    minutes.signed_at = datetime.now(UTC)
    minutes.version += 1
    minutes.content_sha256 = _hash_content(minutes.content_json or {})
    meeting.status = MeetingStatus.SIGNED.value
    _record_revision(db, minutes, actor_id=user.id, change_reason="signed")
    await log_hopro_event(
        db,
        "minutes.signed",
        actor_user_id=user.id,
        target_type="minutes",
        target_id=minutes.id,
        commit=True,
        content_sha256=minutes.content_sha256,
    )
    return _serialize_minutes(minutes)


@router.post(
    "/minutes/{minutes_id}/return/",
    dependencies=[Depends(verify_csrf)],
)
async def return_minutes(
    minutes_id: uuid.UUID,
    payload: MinutesReturnIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Chair returns minutes to the Secretary with a required explanation."""
    minutes = await _load_minutes_for_user(db, user, minutes_id)
    meeting = minutes.meeting
    if user.id != meeting.chair_id:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only the assigned Chair can return meeting minutes.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if minutes.status == MinutesStatus.SIGNED.value:
        raise HoproAPIException(
            code="MINUTES_ALREADY_SIGNED",
            message="Signed minutes cannot be returned.",
            status_code=status.HTTP_409_CONFLICT,
        )
    reason = payload.reason.strip()
    if not reason:
        raise HoproAPIException(
            code="REASON_REQUIRED",
            message="A non-empty return reason is required.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    minutes.status = MinutesStatus.RETURNED.value
    minutes.return_reason = reason
    minutes.version += 1
    _record_revision(db, minutes, actor_id=user.id, change_reason=f"returned:{reason[:120]}")
    await log_hopro_event(
        db,
        "minutes.returned",
        actor_user_id=user.id,
        target_type="minutes",
        target_id=minutes.id,
        commit=True,
        version=minutes.version,
    )
    return _serialize_minutes(minutes)


@router.get("/minutes/{minutes_id}/export/")
async def export_minutes(
    minutes_id: uuid.UUID,
    file_format: str = Query(default="docx", alias="format"),
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Export meeting minutes as DOCX or PDF with optional draft watermark."""
    minutes = await _load_minutes_for_user(db, user, minutes_id)
    meeting = minutes.meeting
    fmt = file_format.lower().strip()
    if fmt not in ("docx", "pdf"):
        raise HoproAPIException(
            code="INVALID_EXPORT_FORMAT",
            message="Supported export formats are 'docx' and 'pdf'.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    scheduled_iso = meeting.scheduled_at.strftime("%Y-%m-%d %H:%M UTC")
    if fmt == "docx":
        raw = render_minutes_docx(minutes, meeting.title, scheduled_iso)
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        raw = render_minutes_pdf(minutes, meeting.title, scheduled_iso, allow_fallback=True)
        media_type = "application/pdf"

    filename = quote(f"bien-ban-{minutes.meeting_id}.{fmt}")
    await log_hopro_event(
        db,
        "minutes.exported",
        actor_user_id=user.id,
        target_type="minutes",
        target_id=minutes.id,
        commit=True,
        export_format=fmt,
    )
    return Response(
        content=raw,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )


@router.get("/audio/{audio_id}/snippet/")
async def get_audio_snippet(
    audio_id: uuid.UUID,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Return encrypted audio bytes for an authorized meeting participant if not yet purged."""
    audio = (
        await db.execute(
            select(MeetingAudio)
            .options(selectinload(MeetingAudio.meeting))
            .where(MeetingAudio.id == audio_id)
        )
    ).scalar_one_or_none()
    if audio is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Audio recording not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if audio.status == AudioStatus.DELETED.value or audio.deleted_at is not None:
        raise HoproAPIException(
            code="AUDIO_DELETED",
            message="This audio recording has been permanently purged per retention policy.",
            status_code=status.HTTP_410_GONE,
        )
    await check_meeting_content_access(db, user, audio.meeting)

    s3 = S3StorageService(settings)
    client = s3.build_client(override_domain=False)
    try:
        obj = client.get_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=audio.file_key)
        raw = obj["Body"].read()
    except ClientError as exc:
        err_code = exc.response.get("Error", {}).get("Code", "")
        if err_code in ("NoSuchKey", "404"):
            raise HoproAPIException(
                code="AUDIO_DELETED",
                message="Audio object is no longer available in storage.",
                status_code=status.HTTP_410_GONE,
            ) from exc
        raise HoproAPIException(
            code="STORAGE_UNAVAILABLE",
            message="Failed to retrieve audio snippet from object storage.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return Response(
        content=raw,
        media_type="audio/wav",
        headers={"Content-Disposition": f'inline; filename="{audio.id}.wav"'},
    )
