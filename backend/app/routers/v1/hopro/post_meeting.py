"""HopRo post-meeting normalization, LLM review, and speaker pending-words resolution."""

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, Request, status
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_db, get_optional_user, get_redis, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import (
    check_meeting_content_access,
    get_hopro_user,
    get_or_create_profile,
    resolve_meeting_by_ref,
)
from app.core.security import verify_internal_token
from app.models.core import User
from app.models.hopro import (
    ChangeActor,
    HoproMeeting,
    LearnedReadingStatus,
    MarkedWord,
    MarkedWordStatus,
    MeetingMinutes,
    PendingLearnedReading,
    TermCategory,
    TerminologyEntry,
    TranscriptSegment,
    VoiceProfileGroup,
)
from app.services.hopro_audit import log_hopro_event
from app.services.hopro_domain import broadcast_meeting_event
from app.workers.tasks.post_meeting import (
    run_llm_review_for_meeting,
    run_normalization_for_meeting,
)

router = APIRouter(tags=["hopro-post-meeting"])


class ResolveMarkedWordIn(BaseModel):
    action: str = Field(pattern="^(select|custom|keep)$")
    selected_word: str = ""


async def _authorize_secretary_or_internal(
    request: Request,
    meeting: HoproMeeting,
    db: AsyncSession,
    settings: Settings,
    x_hopro_internal_token: str | None,
) -> User | None:
    """Allow internal service token OR CSRF-verified meeting secretary."""
    if x_hopro_internal_token and verify_internal_token(
        x_hopro_internal_token, settings.HOPRO_INTERNAL_API_TOKEN
    ):
        return None

    user = await get_optional_user(request=request, db=db, settings=settings)
    if user is None:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    user.hopro_profile = await get_or_create_profile(db, user)
    if user.hopro_profile.must_change_password:
        raise HoproAPIException(
            code="PASSWORD_CHANGE_REQUIRED",
            message="You must change your temporary password before accessing this resource.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    await verify_csrf(request=request, settings=settings)
    await check_meeting_content_access(db, user, meeting)
    if user.id != meeting.secretary_id:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only the meeting secretary may trigger post-meeting processing.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


@router.post("/meetings/{meeting_id}/normalize/")
async def normalize_meeting_transcript(
    meeting_id: str,
    request: Request,
    x_hopro_internal_token: str | None = Header(default=None, alias="X-Hopro-Internal-Token"),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Run deterministic luat so normalization across a meeting's transcript segments."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    actor = await _authorize_secretary_or_internal(
        request, meeting, db, settings, x_hopro_internal_token
    )
    normalized_count, ambiguous_count = await run_normalization_for_meeting(db, meeting)
    await broadcast_meeting_event(
        redis,
        str(meeting.id),
        "transcript.normalized",
        {
            "meeting_id": str(meeting.id),
            "normalized_count": normalized_count,
            "ambiguous_count": ambiguous_count,
        },
    )
    await log_hopro_event(
        db,
        "post_meeting.normalized",
        actor_user_id=actor.id if actor else None,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
        normalized_count=normalized_count,
        ambiguous_count=ambiguous_count,
    )
    return {
        "meeting_id": str(meeting.id),
        "normalized_count": normalized_count,
        "ambiguous_count": ambiguous_count,
    }


@router.post("/meetings/{meeting_id}/review-marked/")
async def review_meeting_marked_words(
    meeting_id: str,
    request: Request,
    x_hopro_internal_token: str | None = Header(default=None, alias="X-Hopro-Internal-Token"),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Run constrained LLM disambiguation for uncertain marked spans."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    actor = await _authorize_secretary_or_internal(
        request, meeting, db, settings, x_hopro_internal_token
    )
    stats = await run_llm_review_for_meeting(db, meeting)
    await broadcast_meeting_event(
        redis,
        str(meeting.id),
        "marked_words.reviewed",
        {"meeting_id": str(meeting.id), **stats},
    )
    await log_hopro_event(
        db,
        "post_meeting.llm_reviewed",
        actor_user_id=actor.id if actor else None,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
        **stats,
    )
    return {"meeting_id": str(meeting.id), **stats}


@router.get("/me/pending-words/")
async def list_my_pending_words(
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Return assigned, non-expired uncertain words awaiting confirmation by caller."""
    now = datetime.now(UTC)
    stmt = (
        select(MarkedWord)
        .join(TranscriptSegment, MarkedWord.segment_id == TranscriptSegment.id)
        .options(selectinload(MarkedWord.segment).selectinload(TranscriptSegment.meeting))
        .where(
            TranscriptSegment.speaker_id == user.id,
            MarkedWord.assigned_to_speaker.is_(True),
            MarkedWord.status == MarkedWordStatus.UNCERTAIN.value,
        )
        .order_by(MarkedWord.created_at)
    )
    rows = (await db.execute(stmt)).scalars().all()
    results = []
    for mw in rows:
        if mw.expires_at is not None and mw.expires_at <= now:
            continue
        seg = mw.segment
        meeting = seg.meeting
        results.append(
            {
                "id": str(mw.id),
                "meeting_id": str(meeting.id),
                "meeting_title": meeting.title,
                "segment_id": str(seg.id),
                "segment_text": seg.final_text,
                "start_ms": seg.start_ms,
                "original_word": mw.original_word,
                "candidates": list(mw.candidates or []),
                "phonetic_group_id": mw.phonetic_group_id,
                "delta_score": mw.delta_score,
                "expires_at": mw.expires_at.isoformat() if mw.expires_at else None,
            }
        )
        if len(results) >= 10:
            break
    return {"count": len(results), "results": results}


def _replace_in_minutes_content(node: Any, old_word: str, new_word: str) -> Any:
    if isinstance(node, str):
        return node.replace(old_word, new_word)
    if isinstance(node, list):
        return [_replace_in_minutes_content(item, old_word, new_word) for item in node]
    if isinstance(node, dict):
        return {k: _replace_in_minutes_content(v, old_word, new_word) for k, v in node.items()}
    return node


async def _update_bayesian_voice_profile(
    db: AsyncSession,
    *,
    speaker_id: uuid.UUID | None,
    group_id: int | None,
    merged: bool,
) -> None:
    if speaker_id is None or group_id is None or not (1 <= group_id <= 13):
        return
    vpg = (
        await db.execute(
            select(VoiceProfileGroup).where(
                VoiceProfileGroup.user_id == speaker_id,
                VoiceProfileGroup.group_id == group_id,
            )
        )
    ).scalar_one_or_none()
    if vpg is None:
        vpg = VoiceProfileGroup(
            user_id=speaker_id,
            group_id=group_id,
            measured_count=0,
            merged_count=0,
        )
        db.add(vpg)
        await db.flush()
    vpg.measured_count += 1
    if merged:
        vpg.merged_count += 1
    alpha, beta_val = 1.0, 4.0
    vpg.probability = round(
        (vpg.merged_count + alpha) / (vpg.measured_count + alpha + beta_val), 4
    )


async def _record_pending_learned_reading(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID,
    canonical_text: str,
    heard_syllables: str,
) -> bool:
    term = (
        await db.execute(
            select(TerminologyEntry).where(
                TerminologyEntry.deleted_at.is_(None),
                func.lower(TerminologyEntry.canonical_text) == canonical_text.lower(),
            )
        )
    ).scalar_one_or_none()
    if term is None:
        term = TerminologyEntry(
            canonical_text=canonical_text,
            category=TermCategory.PROPER_NOUN.value,
            vi_readings=[],
            en_readings=[],
            learned_readings=[],
            source="speaker_suggestion",
            created_by_id=actor_id,
        )
        db.add(term)
        await db.flush()

    existing = (
        await db.execute(
            select(PendingLearnedReading).where(
                PendingLearnedReading.term_id == term.id,
                PendingLearnedReading.heard_syllables == heard_syllables,
                PendingLearnedReading.status == LearnedReadingStatus.PENDING.value,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(
            PendingLearnedReading(
                term_id=term.id,
                heard_syllables=heard_syllables,
                hit_count=1,
                status=LearnedReadingStatus.PENDING.value,
            )
        )
    else:
        existing.hit_count += 1
    return True


@router.post(
    "/marked-words/{word_id}/resolve/",
    dependencies=[Depends(verify_csrf)],
)
async def resolve_marked_word(
    word_id: uuid.UUID,
    payload: ResolveMarkedWordIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Resolve an uncertain MarkedWord by speaker selection, custom input, or keep."""
    mw = (
        await db.execute(
            select(MarkedWord)
            .options(selectinload(MarkedWord.segment).selectinload(TranscriptSegment.meeting))
            .where(MarkedWord.id == word_id)
        )
    ).scalar_one_or_none()
    if mw is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Marked word not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    seg = mw.segment
    meeting = seg.meeting
    if user.id not in (seg.speaker_id, meeting.secretary_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You cannot resolve this marked word.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    now = datetime.now(UTC)
    if mw.expires_at is not None and mw.expires_at <= now and user.id != meeting.secretary_id:
        raise HoproAPIException(
            code="PENDING_WORD_EXPIRED",
            message=(
                "The 24-hour resolution window has expired and this word escalated "
                "to the secretary."
            ),
            status_code=status.HTTP_410_GONE,
        )

    selected = payload.selected_word.strip()
    if payload.action in ("select", "custom") and not selected:
        raise HoproAPIException(
            code="VALIDATION_ERROR",
            message="selected_word is required for select/custom actions.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if payload.action == "select" and mw.candidates and selected not in mw.candidates:
        raise HoproAPIException(
            code="INVALID_CANDIDATE",
            message="Selected word must be chosen from candidates (use action='custom' otherwise).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    actor_role = (
        ChangeActor.SECRETARY.value
        if user.id == meeting.secretary_id and user.id != seg.speaker_id
        else ChangeActor.SPEAKER.value
    )
    created_learned_reading = False
    mw.status = MarkedWordStatus.CHANGED.value
    mw.changed_by = actor_role
    mw.assigned_to_speaker = False

    if payload.action == "keep":
        mw.replacement_word = mw.original_word
    else:
        mw.replacement_word = selected
        if mw.original_word and mw.original_word in seg.final_text:
            seg.final_text = seg.final_text.replace(mw.original_word, selected, 1)

        minutes = (
            await db.execute(
                select(MeetingMinutes).where(MeetingMinutes.meeting_id == meeting.id)
            )
        ).scalar_one_or_none()
        if minutes is not None and not minutes.signed_at:
            minutes.content_json = _replace_in_minutes_content(
                minutes.content_json, mw.original_word, selected
            )

        await _update_bayesian_voice_profile(
            db,
            speaker_id=seg.speaker_id,
            group_id=mw.phonetic_group_id,
            merged=(selected != mw.original_word),
        )
        if payload.action == "custom" and selected != mw.original_word:
            created_learned_reading = await _record_pending_learned_reading(
                db,
                actor_id=user.id,
                canonical_text=selected,
                heard_syllables=mw.original_word,
            )

    await log_hopro_event(
        db,
        "marked_word.resolved",
        actor_user_id=user.id,
        target_type="marked_word",
        target_id=mw.id,
        commit=True,
        action=payload.action,
        created_learned_reading=created_learned_reading,
    )
    return {
        "id": str(mw.id),
        "status": mw.status,
        "replacement_word": mw.replacement_word,
        "changed_by": mw.changed_by,
        "segment_final_text": seg.final_text,
        "created_learned_reading": created_learned_reading,
    }
