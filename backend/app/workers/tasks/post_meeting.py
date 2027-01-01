"""Post-meeting async & Celery orchestration tracking `hopro_pipeline_jobs`."""

import asyncio
import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.live_adapters import get_llm_reviewer, get_minutes_drafter
from app.ai.protocols import LLMReviewInput
from app.db.session import get_session_factory
from app.models.core import User
from app.models.hopro import (
    ChangeActor,
    HoproMeeting,
    HoproPipelineJob,
    MarkedWord,
    MarkedWordStatus,
    MeasurementUnit,
    MeetingConclusion,
    MeetingMinutes,
    MeetingMinutesRevision,
    MeetingStatus,
    MeetingTermOverride,
    MinutesStatus,
    MinutesTemplate,
    PipelineJobStatus,
    TranscriptSegment,
)
from app.services.hopro_audit import log_hopro_event, log_hopro_event_sync
from app.services.hopro_constants import PENDING_WORDS_MAX_PER_MEETING, PENDING_WORDS_TTL_HOURS
from app.services.hopro_domain import (
    build_unit_map,
    cross_check_minutes,
    normalize_spoken_numbers,
)
from app.workers.celery_app import celery_app
from app.workers.db_sync import get_sync_session


async def run_normalization_for_meeting(
    db: AsyncSession, meeting: HoproMeeting
) -> tuple[int, int]:
    """Run deterministic luat so normalization across all meeting segments."""
    units = list((await db.execute(select(MeasurementUnit))).scalars().all())
    unit_map = build_unit_map(units)
    segments = list(
        (
            await db.execute(
                select(TranscriptSegment)
                .where(TranscriptSegment.meeting_id == meeting.id)
                .order_by(TranscriptSegment.start_ms, TranscriptSegment.sequence)
            )
        )
        .scalars()
        .all()
    )

    normalized_count = 0
    ambiguous_count = 0
    for segment in segments:
        res = normalize_spoken_numbers(segment.final_text, unit_map=unit_map)
        if not res.edits:
            continue
        if res.normalized_text != segment.final_text:
            segment.final_text = res.normalized_text

        for edit in res.edits:
            if edit.status == "changed":
                normalized_count += 1
                db.add(
                    MarkedWord(
                        segment_id=segment.id,
                        char_start=edit.char_start,
                        char_end=edit.char_end,
                        original_word=edit.original_word,
                        replacement_word=edit.replacement_word,
                        candidates=[edit.replacement_word],
                        status=MarkedWordStatus.CHANGED.value,
                        changed_by=ChangeActor.RULE.value,
                        rationale="Chuẩn hóa tự động theo luật số.",
                    )
                )
            else:
                ambiguous_count += 1
                existing = (
                    await db.execute(
                        select(MarkedWord).where(
                            MarkedWord.segment_id == segment.id,
                            MarkedWord.char_start == edit.char_start,
                            MarkedWord.char_end == edit.char_end,
                            MarkedWord.original_word == edit.original_word,
                        )
                    )
                ).scalar_one_or_none()
                if existing is None:
                    db.add(
                        MarkedWord(
                            segment_id=segment.id,
                            char_start=edit.char_start,
                            char_end=edit.char_end,
                            original_word=edit.original_word,
                            replacement_word="",
                            candidates=[],
                            status=MarkedWordStatus.UNCERTAIN.value,
                            changed_by=ChangeActor.RULE.value,
                            rationale="Số mơ hồ, giữ nguyên chờ xác nhận.",
                        )
                    )
    await db.commit()
    return normalized_count, ambiguous_count


async def run_llm_review_for_meeting(
    db: AsyncSession, meeting: HoproMeeting
) -> dict[str, Any]:
    """Invoke constrained LLMReviewAdapter with strict candidate validation."""
    uncertain_words = list(
        (
            await db.execute(
                select(MarkedWord)
                .join(TranscriptSegment, MarkedWord.segment_id == TranscriptSegment.id)
                .options(selectinload(MarkedWord.segment))
                .where(
                    TranscriptSegment.meeting_id == meeting.id,
                    MarkedWord.status == MarkedWordStatus.UNCERTAIN.value,
                )
                .order_by(TranscriptSegment.start_ms, MarkedWord.char_start)
            )
        )
        .scalars()
        .all()
    )
    if not uncertain_words:
        return {
            "selected": 0,
            "kept": 0,
            "llm_guesses": 0,
            "rejected_invalid": 0,
            "fallback_used": False,
        }

    segments = list(
        (
            await db.execute(
                select(TranscriptSegment)
                .where(TranscriptSegment.meeting_id == meeting.id)
                .order_by(TranscriptSegment.start_ms, TranscriptSegment.sequence)
            )
        )
        .scalars()
        .all()
    )
    seg_index = {seg.id: idx for idx, seg in enumerate(segments)}
    overrides = list(
        (
            await db.execute(
                select(MeetingTermOverride).where(MeetingTermOverride.meeting_id == meeting.id)
            )
        )
        .scalars()
        .all()
    )
    meeting_terms = [t.canonical_text for t in overrides]

    inputs: list[LLMReviewInput] = []
    word_by_id: dict[str, MarkedWord] = {}
    for mw in uncertain_words:
        idx = seg_index.get(mw.segment_id, 0)
        window = segments[max(0, idx - 2) : min(len(segments), idx + 3)]
        context_text = " ".join(s.final_text for s in window)
        sid = str(mw.id)
        word_by_id[sid] = mw
        inputs.append(
            LLMReviewInput(
                span_id=sid,
                original_word=mw.original_word,
                candidates=list(mw.candidates or []),
                context_text=context_text,
                meeting_terms=meeting_terms,
            )
        )

    reviewer = get_llm_reviewer()
    try:
        decisions = await reviewer.review_marked_spans(str(meeting.id), inputs)
    except Exception as exc:
        await log_hopro_event(
            db,
            "post_meeting.llm_fallback",
            target_type="meeting",
            target_id=meeting.id,
            commit=True,
            outcome="fallback",
            error_type=type(exc).__name__,
        )
        return {
            "selected": 0,
            "kept": len(uncertain_words),
            "llm_guesses": 0,
            "rejected_invalid": 0,
            "fallback_used": True,
        }

    selected = 0
    kept = 0
    llm_guesses = 0
    rejected_invalid = 0
    for decision in decisions:
        mw = word_by_id.get(decision.span_id)
        if mw is None:
            continue
        if decision.action == "select":
            allowed = list(mw.candidates or [])
            if not decision.word or decision.word not in allowed:
                rejected_invalid += 1
                mw.rationale = "LLM selection rejected (outside candidate list)."
                continue
            mw.replacement_word = decision.word
            mw.status = MarkedWordStatus.CHANGED.value
            mw.changed_by = ChangeActor.LLM.value
            mw.rationale = decision.rationale
            if mw.original_word in mw.segment.final_text:
                mw.segment.final_text = mw.segment.final_text.replace(
                    mw.original_word, decision.word, 1
                )
            selected += 1
        elif decision.action == "guess":
            mw.replacement_word = (decision.word or "").strip() or mw.original_word
            mw.status = MarkedWordStatus.LLM_GUESS.value
            mw.changed_by = ChangeActor.LLM.value
            mw.rationale = decision.rationale
            llm_guesses += 1
        else:
            mw.rationale = decision.rationale or mw.rationale
            kept += 1

    await db.commit()
    return {
        "selected": selected,
        "kept": kept,
        "llm_guesses": llm_guesses,
        "rejected_invalid": rejected_invalid,
        "fallback_used": False,
    }


async def assign_pending_words_for_meeting(db: AsyncSession, meeting: HoproMeeting) -> int:
    """Assign at most 10 uncertain words per speaker with 24h TTL."""
    expires_at = datetime.now(UTC) + timedelta(hours=PENDING_WORDS_TTL_HOURS)
    uncertain = list(
        (
            await db.execute(
                select(MarkedWord)
                .join(TranscriptSegment, MarkedWord.segment_id == TranscriptSegment.id)
                .options(selectinload(MarkedWord.segment))
                .where(
                    TranscriptSegment.meeting_id == meeting.id,
                    MarkedWord.status == MarkedWordStatus.UNCERTAIN.value,
                )
                .order_by(TranscriptSegment.start_ms, MarkedWord.char_start)
            )
        )
        .scalars()
        .all()
    )

    per_speaker: dict[UUID, int] = {}
    assigned_total = 0
    for mw in uncertain:
        speaker_id = mw.segment.speaker_id
        if speaker_id is None:
            mw.assigned_to_speaker = False
            mw.expires_at = None
            continue
        cnt = per_speaker.get(speaker_id, 0)
        if cnt < PENDING_WORDS_MAX_PER_MEETING:
            mw.assigned_to_speaker = True
            mw.expires_at = expires_at
            per_speaker[speaker_id] = cnt + 1
            assigned_total += 1
        else:
            mw.assigned_to_speaker = False
            mw.expires_at = None
    await db.commit()
    return assigned_total


async def generate_draft_minutes_for_meeting(
    db: AsyncSession, meeting: HoproMeeting
) -> MeetingMinutes:
    """Build or refresh draft MeetingMinutes, cross-check, and record immutable revision."""
    segments = list(
        (
            await db.execute(
                select(TranscriptSegment)
                .where(TranscriptSegment.meeting_id == meeting.id)
                .order_by(TranscriptSegment.start_ms, TranscriptSegment.sequence)
            )
        )
        .scalars()
        .all()
    )
    conclusions = list(
        (
            await db.execute(
                select(MeetingConclusion)
                .where(MeetingConclusion.meeting_id == meeting.id)
                .order_by(MeetingConclusion.order_index, MeetingConclusion.created_at)
            )
        )
        .scalars()
        .all()
    )

    user_ids = {meeting.chair_id, meeting.secretary_id}
    user_ids.update(s.speaker_id for s in segments if s.speaker_id)
    user_ids.update(c.assignee_id for c in conclusions if c.assignee_id)
    user_ids.update(p.user_id for p in (getattr(meeting, "participants", None) or []))

    users = {
        u.id: u
        for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all()
    }
    chair = users.get(meeting.chair_id)
    secretary = users.get(meeting.secretary_id)
    participant_names = [
        (users[p.user_id].full_name or users[p.user_id].email or str(p.user_id))
        for p in (getattr(meeting, "participants", None) or [])
        if p.user_id in users
    ]

    meeting_meta = {
        "id": str(meeting.id),
        "title": meeting.title,
        "scheduled_at": meeting.scheduled_at.isoformat(),
        "mode": meeting.mode,
        "chair_name": (chair.full_name or str(chair.id)) if chair else "",
        "secretary_name": (secretary.full_name or str(secretary.id)) if secretary else "",
        "participant_names": participant_names,
    }
    seg_dicts = [
        {
            "id": str(s.id),
            "speaker_name": (
                (users[s.speaker_id].full_name or str(s.speaker_id))
                if s.speaker_id and s.speaker_id in users
                else "Thành viên"
            ),
            "final_text": s.final_text,
            "start_ms": s.start_ms,
        }
        for s in segments
    ]
    conc_dicts = [
        {
            "id": str(c.id),
            "content": c.content,
            "assignee_id": str(c.assignee_id) if c.assignee_id else None,
            "assignee_name": (
                (users[c.assignee_id].full_name or str(c.assignee_id))
                if c.assignee_id and c.assignee_id in users
                else None
            ),
            "due_date": c.due_date.isoformat() if c.due_date else None,
            "source_segment_ids": list(c.source_segment_ids or []),
        }
        for c in conclusions
    ]

    drafter = get_minutes_drafter()
    content_json = await drafter.draft_minutes(meeting_meta, seg_dicts, conc_dicts)
    content_json["mismatches"] = cross_check_minutes(
        content_json, [s.final_text for s in segments]
    )

    active_tpl = (
        await db.execute(
            select(MinutesTemplate).where(
                MinutesTemplate.is_active.is_(True),
                MinutesTemplate.placeholders_valid.is_(True),
            )
        )
    ).scalar_one_or_none()

    minutes = (
        await db.execute(select(MeetingMinutes).where(MeetingMinutes.meeting_id == meeting.id))
    ).scalar_one_or_none()
    if minutes is None:
        minutes = MeetingMinutes(
            meeting_id=meeting.id,
            version=1,
            status=MinutesStatus.DRAFT.value,
            content_json=content_json,
            has_watermark=True,
            template_id=active_tpl.id if active_tpl else None,
        )
        db.add(minutes)
        await db.flush()
    else:
        minutes.content_json = content_json
        minutes.status = MinutesStatus.DRAFT.value
        minutes.has_watermark = True
        if active_tpl and minutes.template_id is None:
            minutes.template_id = active_tpl.id
        minutes.version += 1

    digest = hashlib.sha256(
        json.dumps(content_json, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    db.add(
        MeetingMinutesRevision(
            minutes_id=minutes.id,
            version=minutes.version,
            status=minutes.status,
            content_json=content_json,
            content_sha256=digest,
            changed_by=meeting.secretary_id,
            change_reason="AI draft generated",
        )
    )
    await db.commit()
    await db.refresh(minutes)
    return minutes


async def _run_pipeline_async(
    meeting_id: str, job_id: str | None = None, celery_task_id: str = ""
) -> dict[str, Any]:
    factory = get_session_factory()
    async with factory() as db:
        meeting = (
            await db.execute(
                select(HoproMeeting)
                .options(selectinload(HoproMeeting.participants))
                .where(HoproMeeting.id == UUID(meeting_id))
            )
        ).scalar_one()

        job: HoproPipelineJob | None = None
        if job_id:
            job = (
                await db.execute(
                    select(HoproPipelineJob).where(HoproPipelineJob.id == UUID(job_id))
                )
            ).scalar_one_or_none()
        if job is None:
            job = HoproPipelineJob(
                meeting_id=meeting.id,
                job_type="post_meeting",
                status=PipelineJobStatus.RUNNING.value,
                current_step="normalize",
                progress_pct=10,
                attempts=1,
                celery_task_id=celery_task_id,
                started_at=datetime.now(UTC),
            )
            db.add(job)
            await db.commit()
        else:
            job.status = PipelineJobStatus.RUNNING.value
            job.current_step = "normalize"
            job.progress_pct = 10
            job.attempts += 1
            job.celery_task_id = celery_task_id or job.celery_task_id
            job.started_at = datetime.now(UTC)
            await db.commit()

        try:
            norm_count, amb_count = await run_normalization_for_meeting(db, meeting)
            job.current_step = "llm_review"
            job.progress_pct = 40
            await db.commit()

            review_summary = await run_llm_review_for_meeting(db, meeting)
            job.current_step = "assign_pending"
            job.progress_pct = 65
            await db.commit()

            assigned_count = await assign_pending_words_for_meeting(db, meeting)
            job.current_step = "draft_minutes"
            job.progress_pct = 85
            await db.commit()

            minutes = await generate_draft_minutes_for_meeting(db, meeting)
            meeting.status = MeetingStatus.DRAFT.value
            job.status = PipelineJobStatus.SUCCEEDED.value
            job.current_step = "completed"
            job.progress_pct = 100
            job.finished_at = datetime.now(UTC)
            await db.commit()

            await log_hopro_event(
                db,
                "post_meeting.completed",
                target_type="meeting",
                target_id=meeting.id,
                commit=True,
                normalized=norm_count,
                ambiguous=amb_count,
                fallback_used=review_summary["fallback_used"],
            )
            return {
                "meeting_id": str(meeting.id),
                "job_id": str(job.id),
                "normalized_count": norm_count,
                "ambiguous_count": amb_count,
                "review": review_summary,
                "assigned_pending_words": assigned_count,
                "minutes_id": str(minutes.id),
            }
        except Exception as exc:
            meeting.status = MeetingStatus.PROCESSING_FAILED.value
            job.status = PipelineJobStatus.FAILED.value
            job.error_code = type(exc).__name__
            job.finished_at = datetime.now(UTC)
            await db.commit()
            with get_sync_session() as sync_db:
                log_hopro_event_sync(
                    sync_db,
                    "post_meeting.failed",
                    target_type="meeting",
                    target_id=meeting.id,
                    error_type=type(exc).__name__,
                )
                sync_db.commit()
            return {
                "meeting_id": str(meeting.id),
                "job_id": str(job.id),
                "status": MeetingStatus.PROCESSING_FAILED.value,
                "error_type": type(exc).__name__,
            }


@celery_app.task(bind=True, name="app.workers.tasks.post_meeting.run_post_meeting_pipeline")
def run_post_meeting_pipeline(
    self: Any, meeting_id: str, job_id: str | None = None
) -> dict[str, Any]:
    """Execute post-meeting pipeline and track progress in `hopro_pipeline_jobs`."""
    task_id = getattr(self.request, "id", "") or ""
    return asyncio.run(_run_pipeline_async(meeting_id, job_id=job_id, celery_task_id=task_id))
