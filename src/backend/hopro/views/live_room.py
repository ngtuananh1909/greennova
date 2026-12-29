"""Live room consent gate, LiveKit join, recording lifecycle, and conclusion views (SPEC-E04)."""

import hashlib
import uuid
from datetime import timedelta

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import User

from hopro.audit import log_hopro_event
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import (
    ConsentPurpose,
    ConsentRecord,
    HoproMeeting,
    MeetingConclusion,
    MeetingMode,
    MeetingParticipant,
    MeetingStatus,
    RetentionPolicy,
    TranscriptSegment,
)
from hopro.permissions import HasMeetingContentAccess, check_meeting_content_access
from hopro.services.livekit import build_hopro_livekit_credentials
from hopro.services.term_expander import TermExpanderService
from hopro.tasks.post_meeting import run_post_meeting_pipeline
from hopro.views.helpers import get_meeting_by_ref


def broadcast_meeting_event(meeting_id: str, event_type: str, payload: dict) -> None:
    """Broadcast a JSON event to all authorized WS listeners for a meeting."""
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    async_to_sync(channel_layer.group_send)(
        f"hopro_meeting_{meeting_id}",
        {
            "type": "hopro.broadcast",
            "event": {"type": event_type, "payload": payload},
        },
    )


class MeetingRecordingConsentView(HoproViewMixin, APIView):
    """Record explicit per-meeting recording consent (BR-007)."""

    permission_classes = [HasMeetingContentAccess]

    def post(self, request, meeting_id):
        meeting = get_meeting_by_ref(meeting_id)
        check_meeting_content_access(request.user, meeting)

        granted = request.data.get("granted")
        consent_version = str(request.data.get("consent_version") or "v1.0")[:64]
        if granted is not True:
            raise HoproAPIException(
                code="CONSENT_DECLINED",
                message="Recording consent must be explicitly granted to enter.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()
        text_hash = hashlib.sha256(
            f"{ConsentPurpose.MEETING_RECORDING}:{meeting.id}:{consent_version}".encode()
        ).hexdigest()

        with transaction.atomic():
            participant, _ = MeetingParticipant.objects.get_or_create(
                meeting=meeting,
                user=request.user,
            )
            participant.has_consented = True
            participant.consented_at = now
            participant.save(update_fields=["has_consented", "consented_at"])

            ConsentRecord.objects.create(
                user=request.user,
                meeting=meeting,
                purpose=ConsentPurpose.MEETING_RECORDING,
                consent_version=consent_version,
                consent_text_hash=text_hash,
                granted_at=now,
            )

        log_hopro_event(
            "meeting.consent.granted",
            actor_id=request.user.id,
            target_id=meeting.id,
        )
        return Response(
            {"has_consented": True, "consented_at": now.isoformat()},
            status=status.HTTP_201_CREATED,
        )


class MeetingJoinView(HoproViewMixin, APIView):
    """Consent-gated LiveKit join returning speaker-specific expanded terms."""

    permission_classes = [HasMeetingContentAccess]

    def post(self, request, meeting_id):
        meeting = get_meeting_by_ref(meeting_id, select_related=("room",))
        check_meeting_content_access(request.user, meeting)

        if meeting.status == MeetingStatus.CANCELLED:
            raise HoproAPIException(
                code="MEETING_CANCELLED",
                message="Cuộc họp đã bị hủy.",
                status_code=status.HTTP_409_CONFLICT,
            )

        if meeting.room.is_encrypted:
            raise HoproAPIException(
                code="E2EE_INCOMPATIBLE",
                message="Không thể ghi âm và gỡ băng khi phòng bật mã hóa đầu cuối (E2EE).",
                status_code=status.HTTP_409_CONFLICT,
            )

        participant = MeetingParticipant.objects.filter(
            meeting=meeting,
            user=request.user,
        ).first()
        has_active_consent = ConsentRecord.objects.filter(
            user=request.user,
            meeting=meeting,
            purpose=ConsentPurpose.MEETING_RECORDING,
            withdrawn_at__isnull=True,
        ).exists()

        if participant is None or not participant.has_consented or not has_active_consent:
            raise HoproAPIException(
                code="RECORDING_CONSENT_REQUIRED",
                message="Cần đồng ý ghi âm cuộc họp trước khi tham gia.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        is_remote_playback = bool(request.data.get("is_remote_playback_device", False))
        if meeting.mode in (MeetingMode.IN_ROOM, MeetingMode.HYBRID) and is_remote_playback:
            MeetingParticipant.objects.filter(meeting=meeting).exclude(
                id=participant.id
            ).update(is_remote_playback_device=False)
            participant.is_remote_playback_device = True
            participant.save(update_fields=["is_remote_playback_device"])

        expanded_terms = TermExpanderService.expand_for_speaker(meeting, request.user)
        livekit_creds = build_hopro_livekit_credentials(meeting, request.user)

        log_hopro_event(
            "meeting.joined",
            actor_id=request.user.id,
            target_id=meeting.id,
            expanded_term_count=len(expanded_terms),
        )
        return Response(
            {
                "livekit_url": livekit_creds["url"],
                "token": livekit_creds["token"],
                "room_id": livekit_creds["room"],
                "room_slug": meeting.room.slug,
                "expanded_term_count": len(expanded_terms),
                "expanded_terms": expanded_terms,
                "meeting_status": meeting.status,
                "late_join": meeting.status == MeetingStatus.LIVE,
                "is_remote_playback_device": participant.is_remote_playback_device,
            },
            status=status.HTTP_200_OK,
        )


class _SecretaryLifecycleBaseView(HoproViewMixin, APIView):
    """Shared Secretary authorization for recording lifecycle actions."""

    permission_classes = [HasMeetingContentAccess]

    def _get_secretary_meeting(self, request, meeting_id) -> HoproMeeting:
        meeting = get_meeting_by_ref(meeting_id, select_related=("room",))
        check_meeting_content_access(request.user, meeting)
        if request.user.id not in (meeting.secretary_id, meeting.chair_id):
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only the assigned Secretary or Chair may control meeting recording.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return meeting


class MeetingStartRecordingView(_SecretaryLifecycleBaseView):
    """Transition meeting from scheduled -> live and compute audio_delete_at."""

    def post(self, request, meeting_id):
        meeting = self._get_secretary_meeting(request, meeting_id)
        if meeting.room.is_encrypted:
            raise HoproAPIException(
                code="E2EE_INCOMPATIBLE",
                message="Server-side recording is incompatible with E2EE rooms.",
                status_code=status.HTTP_409_CONFLICT,
            )
        if meeting.status not in (MeetingStatus.SCHEDULED, MeetingStatus.PAUSED):
            raise HoproAPIException(
                code="INVALID_TRANSITION",
                message=f"Cannot start recording from status '{meeting.status}'.",
                status_code=status.HTTP_409_CONFLICT,
            )

        policy = RetentionPolicy.get_solo()
        retention_days = meeting.retention_days or policy.default_retention_days
        meeting.status = MeetingStatus.LIVE
        if not meeting.audio_delete_at:
            meeting.audio_delete_at = timezone.now() + timedelta(days=retention_days)
        meeting.save(update_fields=["status", "audio_delete_at", "updated_at"])

        broadcast_meeting_event(
            str(meeting.id),
            "status",
            {"status": meeting.status, "audio_delete_at": meeting.audio_delete_at.isoformat()},
        )
        log_hopro_event("meeting.recording.started", actor_id=request.user.id, target_id=meeting.id)
        return Response(
            {"status": meeting.status, "audio_delete_at": meeting.audio_delete_at.isoformat()},
            status=status.HTTP_200_OK,
        )


class MeetingPauseRecordingView(_SecretaryLifecycleBaseView):
    """Pause active meeting recording (live -> paused)."""

    def post(self, request, meeting_id):
        meeting = self._get_secretary_meeting(request, meeting_id)
        if meeting.status != MeetingStatus.LIVE:
            raise HoproAPIException(
                code="INVALID_TRANSITION",
                message="Meeting must be live to pause recording.",
                status_code=status.HTTP_409_CONFLICT,
            )
        meeting.status = MeetingStatus.PAUSED
        meeting.save(update_fields=["status", "updated_at"])
        broadcast_meeting_event(str(meeting.id), "status", {"status": meeting.status})
        return Response({"status": meeting.status}, status=status.HTTP_200_OK)


class MeetingResumeRecordingView(_SecretaryLifecycleBaseView):
    """Resume paused meeting recording (paused -> live)."""

    def post(self, request, meeting_id):
        meeting = self._get_secretary_meeting(request, meeting_id)
        if meeting.status != MeetingStatus.PAUSED:
            raise HoproAPIException(
                code="INVALID_TRANSITION",
                message="Meeting must be paused to resume recording.",
                status_code=status.HTTP_409_CONFLICT,
            )
        meeting.status = MeetingStatus.LIVE
        meeting.save(update_fields=["status", "updated_at"])
        broadcast_meeting_event(str(meeting.id), "status", {"status": meeting.status})
        return Response({"status": meeting.status}, status=status.HTTP_200_OK)


class MeetingEndRecordingView(_SecretaryLifecycleBaseView):
    """End live recording and enqueue the post-meeting processing Celery chain."""

    def post(self, request, meeting_id):
        meeting = self._get_secretary_meeting(request, meeting_id)
        if meeting.status not in (MeetingStatus.LIVE, MeetingStatus.PAUSED):
            raise HoproAPIException(
                code="INVALID_TRANSITION",
                message="Meeting must be live or paused to end recording.",
                status_code=status.HTTP_409_CONFLICT,
            )
        meeting.status = MeetingStatus.PROCESSING
        meeting.save(update_fields=["status", "updated_at"])

        job_id = str(uuid.uuid4())
        broadcast_meeting_event(
            str(meeting.id),
            "status",
            {"status": meeting.status, "job_id": job_id},
        )
        run_post_meeting_pipeline.delay(str(meeting.id))

        log_hopro_event("meeting.recording.ended", actor_id=request.user.id, target_id=meeting.id)
        return Response(
            {"status": MeetingStatus.PROCESSING, "job_id": job_id},
            status=status.HTTP_202_ACCEPTED,
        )


class SegmentConclusionCreateView(HoproViewMixin, APIView):
    """Mark a live transcript segment as an official conclusion (ket_luan)."""

    permission_classes = [HasMeetingContentAccess]

    def post(self, request, segment_id):
        segment = get_object_or_404(
            TranscriptSegment.objects.select_related("meeting"),
            id=segment_id,
        )
        meeting = segment.meeting
        check_meeting_content_access(request.user, meeting)
        if meeting.secretary_id != request.user.id:
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only the assigned Secretary may mark conclusions.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        content = str(request.data.get("content") or "").strip()
        if not content:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Conclusion content is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        assignee = None
        assignee_id = request.data.get("assignee_id")
        if assignee_id:
            assignee = get_object_or_404(User, id=assignee_id)

        due_date = None
        due_date_raw = request.data.get("due_date")
        if due_date_raw:
            due_date = parse_date(str(due_date_raw))
            if due_date is None:
                raise HoproAPIException(
                    code="VALIDATION_ERROR",
                    message="Invalid due_date format (expected YYYY-MM-DD).",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

        order_index = meeting.conclusions.count() + 1
        conclusion = MeetingConclusion.objects.create(
            meeting=meeting,
            content=content,
            assignee=assignee,
            due_date=due_date,
            source_segment_ids=[str(segment.id)],
            created_by=request.user,
            order_index=order_index,
        )

        payload = {
            "id": str(conclusion.id),
            "content": conclusion.content,
            "assignee_id": str(conclusion.assignee_id) if conclusion.assignee_id else None,
            "due_date": conclusion.due_date.isoformat() if conclusion.due_date else None,
            "source_segment_ids": conclusion.source_segment_ids,
            "order_index": conclusion.order_index,
        }
        broadcast_meeting_event(str(meeting.id), "conclusion", payload)
        return Response(payload, status=status.HTTP_201_CREATED)
