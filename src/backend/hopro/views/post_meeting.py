"""Post-meeting normalization, LLM review, pending-word queue & resolution (SPEC-E06)."""

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from hopro.audit import log_hopro_event
from hopro.constants import PENDING_WORDS_MAX_PER_MEETING
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import (
    AudioStatus,
    ChangeActor,
    HoproMeeting,
    LearnedReadingStatus,
    MarkedWord,
    MarkedWordStatus,
    MeetingMinutes,
    PendingLearnedReading,
    TerminologyEntry,
    VoiceProfileGroup,
)
from hopro.permissions import IsHoproAuthenticated, check_meeting_content_access
from hopro.tasks.post_meeting import run_llm_review_for_meeting, run_normalization_for_meeting
from hopro.views.live_transcript import is_valid_internal_token


def _authorize_secretary_or_internal(request, meeting: HoproMeeting) -> None:
    if is_valid_internal_token(request):
        return
    if not request.user or not request.user.is_authenticated:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="Authentication required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    check_meeting_content_access(request.user, meeting)
    if meeting.secretary_id != request.user.id:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only the assigned Secretary may trigger post-meeting processing.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class MeetingNormalizeView(HoproViewMixin, APIView):
    """Run deterministic luat so normalization on a meeting's transcript."""

    permission_classes = [permissions.AllowAny]

    def post(self, request, meeting_id):
        meeting = get_object_or_404(HoproMeeting, id=meeting_id)
        _authorize_secretary_or_internal(request, meeting)
        normalized_count, ambiguous_count = run_normalization_for_meeting(meeting)
        return Response(
            {
                "normalized_count": normalized_count,
                "ambiguous_count": ambiguous_count,
            },
            status=status.HTTP_200_OK,
        )


class MeetingReviewMarkedView(HoproViewMixin, APIView):
    """Run constrained LLMReviewAdapter on marked uncertain spans."""

    permission_classes = [permissions.AllowAny]

    def post(self, request, meeting_id):
        meeting = get_object_or_404(HoproMeeting, id=meeting_id)
        _authorize_secretary_or_internal(request, meeting)
        summary = run_llm_review_for_meeting(meeting)
        return Response(summary, status=status.HTTP_200_OK)


class PendingWordsListView(HoproViewMixin, APIView):
    """List up to 10 active pending words per meeting for the authenticated speaker."""

    permission_classes = [IsHoproAuthenticated]

    def get(self, request):
        now = timezone.now()
        queryset = (
            MarkedWord.objects.select_related("segment", "segment__meeting", "segment__audio_ref")
            .filter(
                segment__speaker=request.user,
                assigned_to_speaker=True,
                status=MarkedWordStatus.UNCERTAIN,
            )
            .order_by("segment__meeting_id", "segment__start_ms", "char_start")
        )
        meeting_id = request.query_params.get("meeting_id")
        if meeting_id:
            queryset = queryset.filter(segment__meeting_id=meeting_id)

        expired_ids = [
            mw.id for mw in queryset if mw.expires_at is not None and mw.expires_at <= now
        ]
        if expired_ids:
            MarkedWord.objects.filter(id__in=expired_ids).update(assigned_to_speaker=False)

        active_items: list[dict] = []
        per_meeting_count: dict = {}
        for mw in queryset:
            if mw.id in expired_ids:
                continue
            mid = str(mw.segment.meeting_id)
            if per_meeting_count.get(mid, 0) >= PENDING_WORDS_MAX_PER_MEETING:
                continue
            per_meeting_count[mid] = per_meeting_count.get(mid, 0) + 1
            audio = mw.segment.audio_ref
            audio_available = bool(audio and audio.status == AudioStatus.ACTIVE)
            active_items.append(
                {
                    "id": str(mw.id),
                    "meeting_id": mid,
                    "meeting_title": mw.segment.meeting.title,
                    "segment_id": str(mw.segment_id),
                    "segment_text": mw.segment.final_text,
                    "original_word": mw.original_word,
                    "candidates": list(mw.candidates or [])[:3],
                    "phonetic_group_id": mw.phonetic_group_id,
                    "expires_at": mw.expires_at.isoformat() if mw.expires_at else None,
                    "audio_id": str(audio.id) if audio_available else None,
                    "start_ms": mw.segment.start_ms,
                    "end_ms": mw.segment.end_ms,
                }
            )

        return Response(
            {
                "items": active_items,
                "expired_count": len(expired_ids),
            },
            status=status.HTTP_200_OK,
        )


class ResolveMarkedWordView(HoproViewMixin, APIView):
    """Resolve an uncertain/marked word and propagate atomically (FR-030)."""

    permission_classes = [IsHoproAuthenticated]

    def post(self, request, word_id):
        mw = get_object_or_404(
            MarkedWord.objects.select_related("segment", "segment__meeting"),
            id=word_id,
        )
        segment = mw.segment
        meeting = segment.meeting
        check_meeting_content_access(request.user, meeting)

        is_speaker = segment.speaker_id == request.user.id
        is_secretary = meeting.secretary_id == request.user.id
        if not (is_speaker or is_secretary):
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only the original speaker or assigned Secretary can resolve this word.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        now = timezone.now()
        if is_speaker and not is_secretary and mw.expires_at and mw.expires_at <= now:
            mw.assigned_to_speaker = False
            mw.save(update_fields=["assigned_to_speaker"])
            raise HoproAPIException(
                code="PENDING_WORD_EXPIRED",
                message="Thời hạn 24 giờ đã hết. Mục này đã được chuyển cho Thư ký.",
                status_code=status.HTTP_410_GONE,
            )

        chosen_word = str(request.data.get("chosen_word") or "").strip()
        if not chosen_word:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="chosen_word is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        is_term_confirmation = bool(request.data.get("is_term_confirmation", False))
        term_id = request.data.get("term_id")

        profile_updated = False
        pending_reading_id = None

        with transaction.atomic():
            previous_text = mw.replacement_word or mw.original_word
            mw.replacement_word = chosen_word
            mw.status = MarkedWordStatus.CONFIRMED
            mw.changed_by = ChangeActor.SECRETARY if is_secretary and not is_speaker else ChangeActor.SPEAKER
            mw.assigned_to_speaker = False
            mw.save(update_fields=["replacement_word", "status", "changed_by", "assigned_to_speaker"])

            # Update segment final_text
            if previous_text and previous_text in segment.final_text:
                segment.final_text = segment.final_text.replace(previous_text, chosen_word, 1)
                segment.save(update_fields=["final_text"])
            elif mw.original_word and mw.original_word in segment.final_text:
                segment.final_text = segment.final_text.replace(mw.original_word, chosen_word, 1)
                segment.save(update_fields=["final_text"])

            # Propagate into draft minutes if already created
            minutes = MeetingMinutes.objects.filter(meeting=meeting).first()
            if minutes is not None and isinstance(minutes.content_json, dict):
                changed_minutes = False
                for sec in minutes.content_json.get("sections") or []:
                    if isinstance(sec, dict) and previous_text in (sec.get("body") or ""):
                        sec["body"] = sec["body"].replace(previous_text, chosen_word, 1)
                        changed_minutes = True
                if previous_text in (minutes.content_json.get("summary") or ""):
                    minutes.content_json["summary"] = minutes.content_json["summary"].replace(
                        previous_text, chosen_word, 1
                    )
                    changed_minutes = True
                if changed_minutes:
                    minutes.save(update_fields=["content_json", "updated_at"])

            # Update speaker voice profile if this was a phonetic merger and resolved by speaker
            if mw.phonetic_group_id and segment.speaker_id and is_speaker:
                group_row, _ = VoiceProfileGroup.objects.get_or_create(
                    user_id=segment.speaker_id,
                    group_id=mw.phonetic_group_id,
                    defaults={"merged_count": 0, "measured_count": 0},
                )
                group_row.measured_count += 1
                if chosen_word.lower() != mw.original_word.lower():
                    group_row.merged_count += 1
                group_row.save()
                profile_updated = True

            # Enqueue text-only ASR-heard syllables into self-learning queue (cach_doc_hoc_duoc)
            if is_term_confirmation:
                term_obj = None
                if term_id:
                    term_obj = TerminologyEntry.objects.filter(
                        id=term_id, deleted_at__isnull=True
                    ).first()
                if term_obj is None:
                    term_obj = TerminologyEntry.objects.filter(
                        canonical_text__iexact=chosen_word,
                        deleted_at__isnull=True,
                    ).first()
                if term_obj is not None:
                    pending_obj, created = PendingLearnedReading.objects.get_or_create(
                        term=term_obj,
                        heard_syllables=mw.original_word,
                        status=LearnedReadingStatus.PENDING,
                        defaults={"hit_count": 1},
                    )
                    if not created:
                        pending_obj.hit_count += 1
                        pending_obj.save(update_fields=["hit_count", "updated_at"])
                    pending_reading_id = str(pending_obj.id)

        log_hopro_event(
            "marked_word.resolved",
            actor_id=request.user.id,
            target_id=mw.id,
            profile_updated=profile_updated,
        )
        return Response(
            {
                "id": str(mw.id),
                "status": mw.status,
                "chosen_word": chosen_word,
                "profile_updated": profile_updated,
                "pending_reading_id": pending_reading_id,
            },
            status=status.HTTP_200_OK,
        )
