"""Post-meeting Celery orchestration & 24h pending-word escalation (SPEC-E06)."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from core.tasks._task import task

from hopro.ai_adapters import LLMReviewInput, get_llm_reviewer, get_minutes_drafter
from hopro.audit import log_hopro_event
from hopro.constants import PENDING_WORDS_MAX_PER_MEETING, PENDING_WORDS_TTL_HOURS
from hopro.models import (
    ChangeActor,
    HoproMeeting,
    MarkedWord,
    MarkedWordStatus,
    MeetingMinutes,
    MeetingStatus,
    MinutesStatus,
    MinutesTemplate,
    TranscriptSegment,
)
from hopro.services.cross_checker import cross_check_minutes
from hopro.services.normalizer import load_active_unit_map, normalize_spoken_numbers


def run_normalization_for_meeting(meeting: HoproMeeting) -> tuple[int, int]:
    """Run deterministic luat so normalization across all meeting segments."""
    unit_map = load_active_unit_map()
    normalized_count = 0
    ambiguous_count = 0

    for segment in meeting.segments.all():
        res = normalize_spoken_numbers(segment.final_text, unit_map=unit_map)
        if not res.edits:
            continue
        if res.normalized_text != segment.final_text:
            segment.final_text = res.normalized_text
            segment.save(update_fields=["final_text"])

        for edit in res.edits:
            if edit.status == "changed":
                normalized_count += 1
                MarkedWord.objects.create(
                    segment=segment,
                    char_start=edit.char_start,
                    char_end=edit.char_end,
                    original_word=edit.original_word,
                    replacement_word=edit.replacement_word,
                    candidates=[edit.replacement_word],
                    status=MarkedWordStatus.CHANGED,
                    changed_by=ChangeActor.RULE,
                    rationale="Chuẩn hóa tự động theo luật số.",
                )
            else:
                ambiguous_count += 1
                MarkedWord.objects.get_or_create(
                    segment=segment,
                    char_start=edit.char_start,
                    char_end=edit.char_end,
                    original_word=edit.original_word,
                    defaults={
                        "replacement_word": "",
                        "candidates": [],
                        "status": MarkedWordStatus.UNCERTAIN,
                        "changed_by": ChangeActor.RULE,
                        "rationale": "Số mơ hồ, giữ nguyên chờ xác nhận.",
                    },
                )
    return normalized_count, ambiguous_count


def run_llm_review_for_meeting(meeting: HoproMeeting) -> dict:
    """Invoke constrained LLMReviewAdapter with strict candidate validation."""
    uncertain_words = list(
        MarkedWord.objects.select_related("segment")
        .filter(segment__meeting=meeting, status=MarkedWordStatus.UNCERTAIN)
        .order_by("segment__start_ms", "char_start")
    )
    if not uncertain_words:
        return {
            "selected": 0,
            "kept": 0,
            "llm_guesses": 0,
            "rejected_invalid": 0,
            "fallback_used": False,
        }

    segments = list(meeting.segments.order_by("start_ms", "sequence"))
    seg_index = {seg.id: idx for idx, seg in enumerate(segments)}
    meeting_terms = [t.canonical_text for t in meeting.term_overrides.all()]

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
        decisions = reviewer.review_marked_spans(str(meeting.id), inputs)
    except Exception as exc:  # noqa: BLE001
        log_hopro_event(
            "post_meeting.llm_fallback",
            target_id=meeting.id,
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
                mw.save(update_fields=["rationale"])
                continue
            mw.replacement_word = decision.word
            mw.status = MarkedWordStatus.CHANGED
            mw.changed_by = ChangeActor.LLM
            mw.rationale = decision.rationale
            mw.save(update_fields=["replacement_word", "status", "changed_by", "rationale"])
            seg = mw.segment
            if mw.original_word in seg.final_text:
                seg.final_text = seg.final_text.replace(mw.original_word, decision.word, 1)
                seg.save(update_fields=["final_text"])
            selected += 1
        elif decision.action == "guess":
            guess_word = (decision.word or "").strip() or mw.original_word
            mw.replacement_word = guess_word
            mw.status = MarkedWordStatus.LLM_GUESS
            mw.changed_by = ChangeActor.LLM
            mw.rationale = decision.rationale
            mw.save(update_fields=["replacement_word", "status", "changed_by", "rationale"])
            llm_guesses += 1
        else:
            mw.rationale = decision.rationale or mw.rationale
            mw.save(update_fields=["rationale"])
            kept += 1

    return {
        "selected": selected,
        "kept": kept,
        "llm_guesses": llm_guesses,
        "rejected_invalid": rejected_invalid,
        "fallback_used": False,
    }


def assign_pending_words_for_meeting(meeting: HoproMeeting) -> int:
    """Assign at most 10 uncertain words per speaker with 24h TTL; excess goes to Secretary."""
    now = timezone.now()
    expires_at = now + timedelta(hours=PENDING_WORDS_TTL_HOURS)
    uncertain = list(
        MarkedWord.objects.select_related("segment")
        .filter(segment__meeting=meeting, status=MarkedWordStatus.UNCERTAIN)
        .order_by("segment__start_ms", "char_start")
    )

    per_speaker_count: dict = {}
    assigned_total = 0
    for mw in uncertain:
        speaker_id = mw.segment.speaker_id
        if speaker_id is None:
            mw.assigned_to_speaker = False
            mw.expires_at = None
            mw.save(update_fields=["assigned_to_speaker", "expires_at"])
            continue

        count = per_speaker_count.get(speaker_id, 0)
        if count < PENDING_WORDS_MAX_PER_MEETING:
            mw.assigned_to_speaker = True
            mw.expires_at = expires_at
            per_speaker_count[speaker_id] = count + 1
            assigned_total += 1
        else:
            mw.assigned_to_speaker = False
            mw.expires_at = None
        mw.save(update_fields=["assigned_to_speaker", "expires_at"])
    return assigned_total


def generate_draft_minutes_for_meeting(meeting: HoproMeeting) -> MeetingMinutes:
    """Build or refresh draft MeetingMinutes and run automated cross-check."""
    segments = list(meeting.segments.select_related("speaker").order_by("start_ms", "sequence"))
    conclusions = list(meeting.conclusions.select_related("assignee").order_by("order_index", "created_at"))

    meeting_meta = {
        "id": str(meeting.id),
        "title": meeting.title,
        "scheduled_at": meeting.scheduled_at.isoformat(),
        "mode": meeting.mode,
        "chair_name": meeting.chair.full_name or str(meeting.chair),
        "secretary_name": meeting.secretary.full_name or str(meeting.secretary),
        "participant_names": [
            p.user.full_name or str(p.user)
            for p in meeting.participants.select_related("user").all()
        ],
    }
    seg_dicts = [
        {
            "id": str(s.id),
            "speaker_name": (s.speaker.full_name or str(s.speaker)) if s.speaker else "Thành viên",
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
            "assignee_name": (c.assignee.full_name or str(c.assignee)) if c.assignee else None,
            "due_date": c.due_date.isoformat() if c.due_date else None,
            "source_segment_ids": c.source_segment_ids,
        }
        for c in conclusions
    ]

    drafter = get_minutes_drafter()
    content_json = drafter.draft_minutes(meeting_meta, seg_dicts, conc_dicts)
    mismatches = cross_check_minutes(content_json, [s.final_text for s in segments])
    content_json["mismatches"] = mismatches

    active_template = MinutesTemplate.objects.filter(is_active=True, placeholders_valid=True).first()
    minutes, created = MeetingMinutes.objects.get_or_create(
        meeting=meeting,
        defaults={
            "version": 1,
            "status": MinutesStatus.DRAFT,
            "content_json": content_json,
            "has_watermark": True,
            "template": active_template,
        },
    )
    if not created:
        minutes.content_json = content_json
        minutes.status = MinutesStatus.DRAFT
        minutes.has_watermark = True
        if active_template and minutes.template is None:
            minutes.template = active_template
        minutes.version += 1
        minutes.save()

    return minutes


@task(bind=True)
def run_post_meeting_pipeline(self, meeting_id: str) -> dict:  # noqa: ARG001
    """Execute Steps 1-4 asynchronously after Secretary ends recording."""
    meeting = HoproMeeting.objects.select_related("chair", "secretary").get(id=meeting_id)
    try:
        norm_count, amb_count = run_normalization_for_meeting(meeting)
        review_summary = run_llm_review_for_meeting(meeting)
        assigned_count = assign_pending_words_for_meeting(meeting)
        minutes = generate_draft_minutes_for_meeting(meeting)

        meeting.status = MeetingStatus.DRAFT
        meeting.save(update_fields=["status", "updated_at"])
    except Exception as exc:  # noqa: BLE001
        meeting.status = MeetingStatus.PROCESSING_FAILED
        meeting.save(update_fields=["status", "updated_at"])
        log_hopro_event(
            "post_meeting.failed",
            target_id=meeting.id,
            outcome="failure",
            error_type=type(exc).__name__,
        )
        return {
            "meeting_id": str(meeting.id),
            "status": MeetingStatus.PROCESSING_FAILED,
            "error_type": type(exc).__name__,
        }

    log_hopro_event(
        "post_meeting.completed",
        target_id=meeting.id,
        normalized=norm_count,
        ambiguous=amb_count,
        fallback_used=review_summary["fallback_used"],
    )
    return {
        "meeting_id": str(meeting.id),
        "normalized_count": norm_count,
        "ambiguous_count": amb_count,
        "review": review_summary,
        "assigned_pending_words": assigned_count,
        "minutes_id": str(minutes.id),
    }


@task
def escalate_expired_pending_words() -> int:
    """Escalate pending speaker words past 24h TTL to the Secretary queue."""
    with transaction.atomic():
        updated = MarkedWord.objects.filter(
            assigned_to_speaker=True,
            status=MarkedWordStatus.UNCERTAIN,
            expires_at__lte=timezone.now(),
        ).update(assigned_to_speaker=False)
    if updated:
        log_hopro_event("pending_words.escalated", count=updated)
    return updated
