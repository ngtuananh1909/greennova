"""Internal live ASR ingest and meeting transcript views (SPEC-E05)."""

import hmac
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import User

from hopro.audit import log_hopro_event
from hopro.constants import AI_DRAFT_WATERMARK
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import (
    ChangeActor,
    HoproMeeting,
    MarkedWord,
    MarkedWordStatus,
    MeetingAudio,
    RetentionPolicy,
    SpecialSpan,
    TranscriptSegment,
)
from hopro.permissions import HasMeetingContentAccess, check_meeting_content_access
from hopro.views.helpers import get_meeting_by_ref
from hopro.views.live_room import broadcast_meeting_event


def is_valid_internal_token(request) -> bool:
    """Validate shared internal service bearer token in constant time (fail closed)."""
    raw_expected = getattr(settings, "HOPRO_INTERNAL_API_TOKEN", None)
    expected = str(raw_expected).strip() if raw_expected else ""
    if not expected:
        return False
    auth_header = request.headers.get("Authorization", "")
    token = request.headers.get("X-HopRo-Internal-Token", "")
    if not token and auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
    if not token:
        return False
    return hmac.compare_digest(token, expected)


def serialize_segment(segment: TranscriptSegment) -> dict:
    """Serialize one transcript segment with its SpecialSpans and MarkedWords."""
    return {
        "id": str(segment.id),
        "meeting_id": str(segment.meeting_id),
        "speaker_id": str(segment.speaker_id) if segment.speaker_id else None,
        "speaker_name": (
            (segment.speaker.full_name or str(segment.speaker))
            if segment.speaker
            else "Speaker"
        ),
        "start_ms": segment.start_ms,
        "end_ms": segment.end_ms,
        "snr_db": segment.snr_db,
        "is_overlap": segment.is_overlap,
        "nbest_hypotheses": list(segment.nbest_hypotheses or [])[:8],
        "raw_text": segment.raw_text,
        "final_text": segment.final_text,
        "audio_id": str(segment.audio_ref_id) if segment.audio_ref_id else None,
        "asr_error": segment.asr_error,
        "sequence": segment.sequence,
        "special_spans": [
            {
                "id": str(sp.id),
                "char_start": sp.char_start,
                "char_end": sp.char_end,
                "span_types": sp.span_types,
                "signals": sp.signals,
                "score": sp.score,
                "resolution_text": sp.resolution_text,
                "resolved_by": sp.resolved_by,
            }
            for sp in segment.special_spans.all()
        ],
        "marked_words": [
            {
                "id": str(mw.id),
                "char_start": mw.char_start,
                "char_end": mw.char_end,
                "original_word": mw.original_word,
                "replacement_word": mw.replacement_word,
                "candidates": list(mw.candidates or [])[:3],
                "phonetic_group_id": mw.phonetic_group_id,
                "delta_score": mw.delta_score,
                "status": mw.status,
                "changed_by": mw.changed_by,
                "assigned_to_speaker": mw.assigned_to_speaker,
                "rationale": mw.rationale,
            }
            for mw in segment.marked_words.all()
        ],
    }


class InternalSegmentIngestView(HoproViewMixin, APIView):
    """Internal endpoint called by LiveKit agent to persist & broadcast live segments."""

    permission_classes = [permissions.AllowAny]

    def post(self, request, meeting_id):
        if not is_valid_internal_token(request):
            raise HoproAPIException(
                code="INVALID_INTERNAL_TOKEN",
                message="Invalid internal service token.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        meeting = get_meeting_by_ref(meeting_id)
        speaker = None
        speaker_id = request.data.get("speaker_id")
        if speaker_id:
            speaker = User.objects.filter(id=speaker_id).first()

        raw_text = str(request.data.get("raw_text") or "")
        final_text = str(request.data.get("final_text") or raw_text)
        nbest = list(request.data.get("nbest_hypotheses") or [])[:8]

        try:
            start_ms = int(request.data.get("start_ms", 0))
            end_ms = int(request.data.get("end_ms", 0))
        except (TypeError, ValueError) as exc:
            raise HoproAPIException(
                code="INVALID_TIMESTAMPS",
                message="start_ms and end_ms must be integers.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc
        if start_ms < 0 or end_ms < start_ms:
            raise HoproAPIException(
                code="INVALID_TIMESTAMPS",
                message="end_ms must be greater than or equal to start_ms (>= 0).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            audio_size_bytes = max(0, int(request.data.get("audio_size_bytes", 0)))
        except (TypeError, ValueError) as exc:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="audio_size_bytes must be a non-negative integer.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

        with transaction.atomic():
            audio_ref = None
            audio_key = request.data.get("audio_file_key")
            if audio_key:
                policy = RetentionPolicy.get_solo()
                delete_at = meeting.audio_delete_at or (
                    timezone.now()
                    + timedelta(days=meeting.retention_days or policy.default_retention_days)
                )
                audio_ref = MeetingAudio.objects.create(
                    meeting=meeting,
                    user=speaker,
                    file_key=str(audio_key)[:512],
                    duration_ms=end_ms - start_ms,
                    size_bytes=audio_size_bytes,
                    delete_at=delete_at,
                )

            segment = TranscriptSegment.objects.create(
                meeting=meeting,
                speaker=speaker,
                start_ms=start_ms,
                end_ms=end_ms,
                snr_db=float(request.data.get("snr_db", 20.0)),
                is_overlap=bool(request.data.get("is_overlap", False)),
                nbest_hypotheses=nbest,
                raw_text=raw_text,
                final_text=final_text,
                audio_ref=audio_ref,
                asr_error=bool(request.data.get("asr_error", False)),
                sequence=meeting.segments.count() + 1,
            )

            for sp in request.data.get("special_spans") or []:
                SpecialSpan.objects.create(
                    segment=segment,
                    char_start=int(sp.get("char_start", 0)),
                    char_end=int(sp.get("char_end", 0)),
                    span_types=list(sp.get("span_types") or []),
                    signals=dict(sp.get("signals") or {}),
                    score=float(sp.get("score", 0.0)),
                )

            for mw in request.data.get("marked_words") or []:
                mw_status = mw.get("status") or MarkedWordStatus.UNCERTAIN
                if mw_status not in MarkedWordStatus.values:
                    mw_status = MarkedWordStatus.UNCERTAIN
                changed_by = mw.get("changed_by") or ChangeActor.MACHINE
                if changed_by not in ChangeActor.values:
                    changed_by = ChangeActor.MACHINE
                MarkedWord.objects.create(
                    segment=segment,
                    char_start=int(mw.get("char_start", 0)),
                    char_end=int(mw.get("char_end", 0)),
                    original_word=str(mw.get("original_word") or ""),
                    replacement_word=str(mw.get("replacement_word") or ""),
                    candidates=list(mw.get("candidates") or [])[:3],
                    phonetic_group_id=mw.get("phonetic_group_id"),
                    delta_score=mw.get("delta_score"),
                    status=mw_status,
                    changed_by=changed_by,
                )

        payload = serialize_segment(segment)
        broadcast_meeting_event(str(meeting.id), "segment", payload)
        log_hopro_event("segment.ingested", target_id=segment.id, meeting_id=meeting.id)
        return Response(payload, status=status.HTTP_201_CREATED)


class MeetingTranscriptView(HoproViewMixin, APIView):
    """Retrieve meeting transcript segments and markings (with Admin isolation)."""

    permission_classes = [HasMeetingContentAccess]

    def get(self, request, meeting_id):
        meeting = get_meeting_by_ref(meeting_id)
        check_meeting_content_access(request.user, meeting)
        segments = (
            meeting.segments.select_related("speaker")
            .prefetch_related("special_spans", "marked_words")
            .all()
        )
        return Response(
            {
                "meeting_id": str(meeting.id),
                "watermark": AI_DRAFT_WATERMARK,
                "segments": [serialize_segment(seg) for seg in segments],
            },
            status=status.HTTP_200_OK,
        )
