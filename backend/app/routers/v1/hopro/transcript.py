"""HopRo internal live transcript ingest & meeting transcript listing endpoints."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import get_db, get_redis, require_internal_token
from app.core.hopro_deps import (
    check_meeting_content_access,
    get_hopro_user,
    resolve_meeting_by_ref,
)
from app.models.core import User
from app.models.hopro import (
    MarkedWord,
    MarkedWordStatus,
    SpecialSpan,
    TranscriptSegment,
)
from app.services.hopro_domain import broadcast_meeting_event

router = APIRouter(tags=["hopro-transcript"])


class SpecialSpanIn(BaseModel):
    char_start: int = Field(default=0, ge=0)
    char_end: int = Field(default=0, ge=0)
    span_types: list[str] = Field(default_factory=list)
    signals: dict[str, Any] = Field(default_factory=dict)
    score: float = 0.0
    resolution_text: str = ""
    resolved_by: str = ""


class MarkedWordIn(BaseModel):
    char_start: int = Field(default=0, ge=0)
    char_end: int = Field(default=0, ge=0)
    original_word: str
    candidates: list[str] = Field(default_factory=list)
    phonetic_group_id: int | None = None
    delta_score: float | None = None
    rationale: str = ""


class SegmentIngestIn(BaseModel):
    sequence: int | None = Field(default=None, ge=0)
    speaker_id: str | None = None
    speaker_label: str = Field(default="Unknown", max_length=64)
    start_ms: int = Field(default=0, ge=0)
    end_ms: int = Field(default=0, ge=0)
    raw_text: str = ""
    final_text: str = ""
    is_partial: bool = False
    is_normalized: bool = False
    special_spans: list[SpecialSpanIn] = Field(default_factory=list)
    marked_words: list[MarkedWordIn] = Field(default_factory=list)


def serialize_segment(seg: TranscriptSegment) -> dict[str, Any]:
    """Serialize TranscriptSegment with nested special spans and marked words."""
    speaker = getattr(seg, "speaker", None)
    speaker_name = (
        (speaker.full_name or speaker.email or str(speaker.id))
        if speaker is not None
        else (seg.speaker_label or "Thành viên")
    )
    return {
        "id": str(seg.id),
        "meeting_id": str(seg.meeting_id),
        "sequence": seg.sequence,
        "speaker_id": str(seg.speaker_id) if seg.speaker_id else None,
        "speaker_label": seg.speaker_label,
        "speaker_name": speaker_name,
        "start_ms": seg.start_ms,
        "end_ms": seg.end_ms,
        "raw_text": seg.raw_text,
        "final_text": seg.final_text,
        "is_partial": seg.is_partial,
        "is_normalized": seg.is_normalized,
        "created_at": seg.created_at.isoformat(),
        "special_spans": [
            {
                "id": str(sp.id),
                "char_start": sp.char_start,
                "char_end": sp.char_end,
                "span_types": list(sp.span_types or []),
                "signals": dict(sp.signals or {}),
                "score": sp.score,
                "resolution_text": sp.resolution_text,
                "resolved_by": sp.resolved_by,
            }
            for sp in (getattr(seg, "special_spans", None) or [])
        ],
        "marked_words": [
            {
                "id": str(mw.id),
                "char_start": mw.char_start,
                "char_end": mw.char_end,
                "original_word": mw.original_word,
                "replacement_word": mw.replacement_word,
                "candidates": list(mw.candidates or []),
                "phonetic_group_id": mw.phonetic_group_id,
                "delta_score": mw.delta_score,
                "status": mw.status,
                "changed_by": mw.changed_by,
                "rationale": mw.rationale,
            }
            for mw in (getattr(seg, "marked_words", None) or [])
        ],
    }


@router.post(
    "/internal/meetings/{meeting_id}/segments/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_internal_token)],
)
async def ingest_live_segment(
    meeting_id: str,
    payload: SegmentIngestIn,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> dict[str, Any]:
    """Ingest live ASR segment from GPU worker and broadcast over Redis Pub/Sub."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)

    speaker_user_id: uuid.UUID | None = None
    if payload.speaker_id and payload.speaker_id != "unknown":
        try:
            candidate_uuid = uuid.UUID(str(payload.speaker_id))
        except ValueError:
            candidate_uuid = None
        if candidate_uuid is not None:
            speaker_user_id = (
                await db.execute(select(User.id).where(User.id == candidate_uuid))
            ).scalar_one_or_none()

    sequence = payload.sequence
    if sequence is None:
        max_seq = (
            await db.execute(
                select(TranscriptSegment.sequence)
                .where(TranscriptSegment.meeting_id == meeting.id)
                .order_by(TranscriptSegment.sequence.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        sequence = (max_seq + 1) if max_seq is not None else 0

    seg = TranscriptSegment(
        meeting_id=meeting.id,
        speaker_id=speaker_user_id,
        speaker_label=payload.speaker_label,
        sequence=sequence,
        start_ms=payload.start_ms,
        end_ms=payload.end_ms,
        raw_text=payload.raw_text,
        final_text=payload.final_text or payload.raw_text,
        is_partial=payload.is_partial,
        is_normalized=payload.is_normalized,
    )
    db.add(seg)
    await db.flush()

    for sp in payload.special_spans:
        db.add(
            SpecialSpan(
                segment_id=seg.id,
                char_start=sp.char_start,
                char_end=sp.char_end,
                span_types=list(sp.span_types),
                signals=dict(sp.signals),
                score=sp.score,
                resolution_text=sp.resolution_text,
                resolved_by=sp.resolved_by,
            )
        )

    for mw in payload.marked_words:
        db.add(
            MarkedWord(
                segment_id=seg.id,
                char_start=mw.char_start,
                char_end=mw.char_end,
                original_word=mw.original_word,
                candidates=list(mw.candidates),
                phonetic_group_id=mw.phonetic_group_id,
                delta_score=mw.delta_score,
                status=MarkedWordStatus.UNCERTAIN.value,
                rationale=mw.rationale,
            )
        )

    await db.commit()

    loaded = (
        await db.execute(
            select(TranscriptSegment)
            .options(
                selectinload(TranscriptSegment.speaker),
                selectinload(TranscriptSegment.special_spans),
                selectinload(TranscriptSegment.marked_words),
            )
            .where(TranscriptSegment.id == seg.id)
        )
    ).scalar_one()

    serialized = serialize_segment(loaded)
    event_name = "segment.partial" if loaded.is_partial else "segment.final"
    await broadcast_meeting_event(redis, str(meeting.id), event_name, serialized)
    return serialized


@router.get("/meetings/{meeting_id}/transcript/")
async def get_meeting_transcript(
    meeting_id: str,
    after_seq: int | None = Query(default=None, ge=0),
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List ordered transcript segments for an authorized meeting participant."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)

    stmt = (
        select(TranscriptSegment)
        .options(
            selectinload(TranscriptSegment.speaker),
            selectinload(TranscriptSegment.special_spans),
            selectinload(TranscriptSegment.marked_words),
        )
        .where(TranscriptSegment.meeting_id == meeting.id)
    )
    if after_seq is not None:
        stmt = stmt.where(TranscriptSegment.sequence > after_seq)

    stmt = stmt.order_by(TranscriptSegment.start_ms, TranscriptSegment.sequence)
    rows = (await db.execute(stmt)).scalars().all()
    return {
        "meeting_id": str(meeting.id),
        "status": meeting.status,
        "segments": [serialize_segment(seg) for seg in rows],
    }
