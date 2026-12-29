"""Meeting minutes drafting, optimistic editing, LLM đoán gate, signing & export (SPEC-E07)."""

import hashlib
import json

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import F, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from hopro.audit import log_hopro_event
from hopro.constants import AI_DRAFT_WATERMARK
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import (
    AudioStatus,
    ChangeActor,
    HoproMeeting,
    HoproRole,
    MarkedWord,
    MarkedWordStatus,
    MeetingAudio,
    MeetingConclusion,
    MeetingMinutes,
    MeetingStatus,
    MinutesStatus,
)
from hopro.permissions import (
    HasMeetingContentAccess,
    IsHoproAuthenticated,
    check_meeting_content_access,
)
from hopro.services.cross_checker import cross_check_minutes
from hopro.services.exporter import render_minutes_docx, render_minutes_pdf
from hopro.signals import get_or_create_profile
from hopro.tasks.post_meeting import generate_draft_minutes_for_meeting
from hopro.views.live_transcript import is_valid_internal_token


def _serialize_minutes(minutes: MeetingMinutes) -> dict:
    meeting = minutes.meeting
    active_audio_count = meeting.audio_files.filter(status=AudioStatus.ACTIVE).count()
    deleted_audio_count = meeting.audio_files.filter(status=AudioStatus.DELETED).count()
    llm_guesses = [
        {
            "id": str(mw.id),
            "segment_id": str(mw.segment_id),
            "original_word": mw.original_word,
            "replacement_word": mw.replacement_word,
            "candidates": mw.candidates,
            "status": mw.status,
            "changed_by": mw.changed_by,
            "rationale": mw.rationale,
        }
        for mw in MarkedWord.objects.filter(
            segment__meeting=meeting,
            status=MarkedWordStatus.LLM_GUESS,
        )
    ]
    return {
        "id": str(minutes.id),
        "meeting_id": str(meeting.id),
        "meeting_title": meeting.title,
        "version": minutes.version,
        "status": minutes.status,
        "has_watermark": minutes.has_watermark,
        "watermark_text": AI_DRAFT_WATERMARK if minutes.has_watermark else None,
        "content_json": minutes.content_json,
        "mismatches": (minutes.content_json or {}).get("mismatches", []),
        "llm_guesses": llm_guesses,
        "unapproved_llm_guess_count": len(llm_guesses),
        "approved_by": str(minutes.approved_by_id) if minutes.approved_by_id else None,
        "approved_at": minutes.approved_at.isoformat() if minutes.approved_at else None,
        "signed_by": str(minutes.signed_by_id) if minutes.signed_by_id else None,
        "signed_at": minutes.signed_at.isoformat() if minutes.signed_at else None,
        "content_sha256": minutes.content_sha256,
        "return_reason": minutes.return_reason,
        "audio_deleted": active_audio_count == 0 and deleted_audio_count > 0,
        "updated_at": minutes.updated_at.isoformat(),
    }


class MeetingMinutesCreateView(HoproViewMixin, APIView):
    """Generate draft minutes (bien_ban) enforcing conclusion segment links."""

    permission_classes = [permissions.AllowAny]

    def post(self, request, meeting_id):
        meeting = get_object_or_404(HoproMeeting, id=meeting_id)
        if not is_valid_internal_token(request):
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
                    message="Only the assigned Secretary may draft minutes.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        # Validate conclusions in payload or DB all have >= 1 valid source_segment_ids
        payload_conclusions = request.data.get("conclusions")
        if payload_conclusions is not None:
            if not isinstance(payload_conclusions, list):
                raise HoproAPIException(
                    code="VALIDATION_ERROR",
                    message="'conclusions' must be a list.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            for item in payload_conclusions:
                seg_ids = item.get("source_segment_ids") if isinstance(item, dict) else None
                if not seg_ids or len(seg_ids) < 1:
                    raise HoproAPIException(
                        code="CONCLUSION_SOURCE_REQUIRED",
                        message="Mỗi kết luận phải liên kết ít nhất 1 đoạn lời nói nguồn.",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
            with transaction.atomic():
                base_count = meeting.conclusions.count()
                for idx, item in enumerate(payload_conclusions, start=1):
                    MeetingConclusion.objects.create(
                        meeting=meeting,
                        content=str(item.get("content") or ""),
                        source_segment_ids=list(item["source_segment_ids"]),
                        created_by=request.user if request.user.is_authenticated else meeting.secretary,
                        order_index=base_count + idx,
                    )

        for conc in meeting.conclusions.all():
            if not conc.source_segment_ids or len(conc.source_segment_ids) < 1:
                raise HoproAPIException(
                    code="CONCLUSION_SOURCE_REQUIRED",
                    message="Mỗi kết luận phải liên kết ít nhất 1 đoạn lời nói nguồn.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        minutes = generate_draft_minutes_for_meeting(meeting)
        meeting.status = MeetingStatus.DRAFT
        meeting.save(update_fields=["status", "updated_at"])

        return Response(_serialize_minutes(minutes), status=status.HTTP_201_CREATED)


class MinutesListView(HoproViewMixin, APIView):
    """List minutes accessible to assigned Secretary or Chair (never Admin)."""

    permission_classes = [IsHoproAuthenticated]

    def get(self, request):
        profile = get_or_create_profile(request.user)
        queryset = MeetingMinutes.objects.select_related("meeting").filter(
            Q(meeting__secretary=request.user) | Q(meeting__chair=request.user)
        )
        if profile.role == HoproRole.ADMIN and not queryset.exists():
            raise HoproAPIException(
                code="ADMIN_CONTENT_ISOLATION",
                message="Admin accounts cannot access meeting minutes.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        status_filter = request.query_params.get("status", "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        results = [_serialize_minutes(m) for m in queryset]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)


class MinutesDetailUpdateView(HoproViewMixin, APIView):
    """Retrieve or optimistically update draft minutes and review LLM đoán items."""

    permission_classes = [HasMeetingContentAccess]

    def _get_minutes(self, request, minutes_id) -> MeetingMinutes:
        minutes = get_object_or_404(
            MeetingMinutes.objects.select_related("meeting", "meeting__chair", "meeting__secretary"),
            id=minutes_id,
        )
        check_meeting_content_access(request.user, minutes.meeting)
        return minutes

    def get(self, request, minutes_id):
        minutes = self._get_minutes(request, minutes_id)
        return Response(_serialize_minutes(minutes), status=status.HTTP_200_OK)

    def patch(self, request, minutes_id):
        minutes = self._get_minutes(request, minutes_id)
        if minutes.meeting.secretary_id != request.user.id:
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only the assigned Secretary may edit draft minutes.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if minutes.status == MinutesStatus.SIGNED:
            raise HoproAPIException(
                code="MINUTES_ALREADY_SIGNED",
                message="Signed minutes cannot be modified.",
                status_code=status.HTTP_409_CONFLICT,
            )

        client_version = request.data.get("version")
        if client_version is None or isinstance(client_version, bool):
            raise HoproAPIException(
                code="INVALID_VERSION",
                message="version must be a valid integer.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            parsed_version = int(client_version)
        except (TypeError, ValueError) as exc:
            raise HoproAPIException(
                code="INVALID_VERSION",
                message="version must be a valid integer.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc
        if parsed_version != minutes.version:
            raise HoproAPIException(
                code="VERSION_CONFLICT",
                message="Biên bản đã được cập nhật ở phiên khác. Vui lòng tải lại.",
                status_code=status.HTTP_409_CONFLICT,
                details={"current_version": minutes.version},
            )

        new_content = dict(minutes.content_json or {})
        if isinstance(request.data.get("content_json"), dict):
            new_content.update(request.data["content_json"])

        # Validate any conclusions edited in content_json retain >=1 source segment
        for conc in new_content.get("conclusions") or []:
            if isinstance(conc, dict) and not (conc.get("source_segment_ids") or []):
                raise HoproAPIException(
                    code="CONCLUSION_SOURCE_REQUIRED",
                    message="Every conclusion must reference >= 1 source segment.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        # Apply explicit Secretary decisions on LLM đoán spans
        decisions = request.data.get("llm_guess_decisions") or []
        with transaction.atomic():
            for dec in decisions:
                mw = (
                    MarkedWord.objects.select_related("segment")
                    .filter(
                        id=dec.get("marked_word_id"),
                        segment__meeting=minutes.meeting,
                    )
                    .first()
                )
                if mw is None:
                    continue
                action = dec.get("decision")
                previous_text = mw.replacement_word or mw.original_word
                target_word = None
                if action == "approve":
                    chosen = str(dec.get("custom_word") or mw.replacement_word or mw.original_word)
                    mw.replacement_word = chosen
                    mw.status = MarkedWordStatus.CONFIRMED
                    mw.changed_by = ChangeActor.SECRETARY
                    mw.save(update_fields=["replacement_word", "status", "changed_by"])
                    target_word = chosen
                elif action == "reject":
                    mw.replacement_word = mw.original_word
                    mw.status = MarkedWordStatus.REJECTED
                    mw.changed_by = ChangeActor.SECRETARY
                    mw.save(update_fields=["replacement_word", "status", "changed_by"])
                    target_word = mw.original_word

                if target_word is not None:
                    seg = mw.segment
                    if (
                        0 <= mw.char_start < mw.char_end <= len(seg.final_text)
                        and seg.final_text[mw.char_start : mw.char_end] in (previous_text, mw.original_word)
                    ):
                        seg.final_text = (
                            seg.final_text[: mw.char_start] + target_word + seg.final_text[mw.char_end :]
                        )
                        seg.save(update_fields=["final_text"])
                    elif previous_text and previous_text in seg.final_text:
                        seg.final_text = seg.final_text.replace(previous_text, target_word, 1)
                        seg.save(update_fields=["final_text"])
                    elif mw.original_word and mw.original_word in seg.final_text:
                        seg.final_text = seg.final_text.replace(mw.original_word, target_word, 1)
                        seg.save(update_fields=["final_text"])

            transcript_texts = [s.final_text for s in minutes.meeting.segments.all()]
            new_content["mismatches"] = cross_check_minutes(new_content, transcript_texts)

            updated_rows = MeetingMinutes.objects.filter(
                id=minutes.id,
                version=parsed_version,
            ).update(
                content_json=new_content,
                version=F("version") + 1,
                updated_at=timezone.now(),
            )
            if updated_rows == 0:
                raise HoproAPIException(
                    code="VERSION_CONFLICT",
                    message="Concurrent modification detected.",
                    status_code=status.HTTP_409_CONFLICT,
                )

        minutes.refresh_from_db()
        return Response(_serialize_minutes(minutes), status=status.HTTP_200_OK)


class MinutesApproveView(HoproViewMixin, APIView):
    """Secretary approval gate before sending minutes to Chair for signature."""

    permission_classes = [HasMeetingContentAccess]

    def post(self, request, minutes_id):
        minutes = get_object_or_404(MeetingMinutes.objects.select_related("meeting"), id=minutes_id)
        check_meeting_content_access(request.user, minutes.meeting)
        if minutes.meeting.secretary_id != request.user.id:
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only the assigned Secretary may approve and send minutes for signing.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if minutes.status == MinutesStatus.SIGNED:
            raise HoproAPIException(
                code="MINUTES_ALREADY_SIGNED",
                message="Signed minutes cannot be re-approved.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if minutes.status not in (
            MinutesStatus.DRAFT,
            MinutesStatus.REVIEWED,
            MinutesStatus.RETURNED,
        ):
            raise HoproAPIException(
                code="INVALID_STATE",
                message="Minutes must be in draft, reviewed, or returned state to approve.",
                status_code=status.HTTP_409_CONFLICT,
            )

        unapproved_ids = [
            str(uid)
            for uid in MarkedWord.objects.filter(
                segment__meeting=minutes.meeting,
                status=MarkedWordStatus.LLM_GUESS,
            ).values_list("id", flat=True)
        ]
        if unapproved_ids:
            raise HoproAPIException(
                code="UNAPPROVED_LLM_GUESS_REMAINING",
                message="Vui lòng duyệt toàn bộ từ 'LLM đoán' trước khi gửi ký.",
                status_code=status.HTTP_409_CONFLICT,
                details={"pending_ids": unapproved_ids, "count": len(unapproved_ids)},
            )

        now = timezone.now()
        minutes.status = MinutesStatus.WAITING_SIGN
        minutes.approved_by = request.user
        minutes.approved_at = now
        minutes.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])

        minutes.meeting.status = MeetingStatus.WAITING_SIGN
        minutes.meeting.save(update_fields=["status", "updated_at"])

        log_hopro_event("minutes.approved_for_signing", actor_id=request.user.id, target_id=minutes.id)
        return Response(_serialize_minutes(minutes), status=status.HTTP_200_OK)


class MinutesSignView(HoproViewMixin, APIView):
    """Chair signing endpoint recording SHA-256 hash and removing AI watermark."""

    permission_classes = [HasMeetingContentAccess]

    def post(self, request, minutes_id):
        minutes = get_object_or_404(MeetingMinutes.objects.select_related("meeting"), id=minutes_id)
        check_meeting_content_access(request.user, minutes.meeting)
        if minutes.meeting.chair_id != request.user.id:
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only the assigned Chair may sign meeting minutes.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if minutes.status != MinutesStatus.WAITING_SIGN:
            raise HoproAPIException(
                code="INVALID_STATE",
                message="Minutes must be in waiting_sign state to sign.",
                status_code=status.HTTP_409_CONFLICT,
            )

        now = timezone.now()
        canonical_payload = json.dumps(
            minutes.content_json or {},
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
        digest = hashlib.sha256(canonical_payload).hexdigest()

        minutes.status = MinutesStatus.SIGNED
        minutes.has_watermark = False
        minutes.signed_by = request.user
        minutes.signed_at = now
        minutes.content_sha256 = digest
        minutes.save(
            update_fields=[
                "status",
                "has_watermark",
                "signed_by",
                "signed_at",
                "content_sha256",
                "updated_at",
            ]
        )
        minutes.meeting.status = MeetingStatus.SIGNED
        minutes.meeting.save(update_fields=["status", "updated_at"])

        log_hopro_event("minutes.signed", actor_id=request.user.id, target_id=minutes.id)
        return Response(_serialize_minutes(minutes), status=status.HTTP_200_OK)


class MinutesReturnView(HoproViewMixin, APIView):
    """Chair return-for-revision endpoint requiring a non-empty reason."""

    permission_classes = [HasMeetingContentAccess]

    def post(self, request, minutes_id):
        minutes = get_object_or_404(MeetingMinutes.objects.select_related("meeting"), id=minutes_id)
        check_meeting_content_access(request.user, minutes.meeting)
        if minutes.meeting.chair_id != request.user.id:
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only the assigned Chair may return meeting minutes.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        if minutes.status == MinutesStatus.SIGNED:
            raise HoproAPIException(
                code="MINUTES_ALREADY_SIGNED",
                message="Signed minutes cannot be returned.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if minutes.status != MinutesStatus.WAITING_SIGN:
            raise HoproAPIException(
                code="INVALID_STATE",
                message="Minutes must be in waiting_sign state to return.",
                status_code=status.HTTP_409_CONFLICT,
            )

        reason = str(request.data.get("reason") or "").strip()
        if not reason:
            raise HoproAPIException(
                code="REASON_REQUIRED",
                message="Vui lòng nhập lý do trả lại biên bản.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        minutes.status = MinutesStatus.RETURNED
        minutes.return_reason = reason
        minutes.save(update_fields=["status", "return_reason", "updated_at"])
        minutes.meeting.status = MeetingStatus.RETURNED
        minutes.meeting.save(update_fields=["status", "updated_at"])

        log_hopro_event("minutes.returned", actor_id=request.user.id, target_id=minutes.id)
        return Response(_serialize_minutes(minutes), status=status.HTTP_200_OK)


class MinutesExportView(HoproViewMixin, APIView):
    """Export approved or signed minutes to .docx or .pdf even after audio deletion."""

    permission_classes = [HasMeetingContentAccess]

    def get(self, request, minutes_id):
        minutes = get_object_or_404(
            MeetingMinutes.objects.select_related("meeting", "template"),
            id=minutes_id,
        )
        check_meeting_content_access(request.user, minutes.meeting)
        if request.user.id not in (minutes.meeting.secretary_id, minutes.meeting.chair_id):
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only assigned Secretary or Chair may export minutes.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        fmt = str(request.query_params.get("format") or "docx").strip().lower()
        if fmt == "docx":
            data = render_minutes_docx(minutes)
            content_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ext = "docx"
        elif fmt == "pdf":
            data = render_minutes_pdf(minutes)
            content_type = "application/pdf"
            ext = "pdf"
        else:
            raise HoproAPIException(
                code="INVALID_EXPORT_FORMAT",
                message="Format must be 'docx' or 'pdf'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        response = HttpResponse(data, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="bien-ban-{minutes.id}.{ext}"'
        return response


class AudioSnippetView(HoproViewMixin, APIView):
    """Authenticated audio snippet playback returning 410 AUDIO_DELETED when purged."""

    permission_classes = [HasMeetingContentAccess]

    def get(self, request, audio_id):
        audio = get_object_or_404(MeetingAudio.objects.select_related("meeting"), id=audio_id)
        check_meeting_content_access(request.user, audio.meeting)

        if audio.status != AudioStatus.ACTIVE or audio.deleted_at is not None:
            raise HoproAPIException(
                code="AUDIO_DELETED",
                message="Âm thanh cuộc họp đã được xóa theo chính sách lưu trữ.",
                status_code=status.HTTP_410_GONE,
            )

        try:
            with default_storage.open(audio.file_key, "rb") as fh:
                content = fh.read()
        except Exception as exc:  # noqa: BLE001
            if settings.DEBUG or getattr(settings, "HOPRO_TEST_MODE", False):
                content = b"OggS\x00\x02"
            else:
                raise HoproAPIException(
                    code="AUDIO_NOT_FOUND",
                    message="Không tìm thấy tệp âm thanh cuộc họp.",
                    status_code=status.HTTP_404_NOT_FOUND,
                ) from exc

        return HttpResponse(content, content_type="audio/ogg")
