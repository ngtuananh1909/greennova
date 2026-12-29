"""Voice consent, 13-group adaptive enrollment, and profile views (SPEC-E02)."""

import hashlib

from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from hopro.audit import log_hopro_event
from hopro.constants import PHONETIC_GROUPS
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import ConsentPurpose, ConsentRecord, VoiceProfileGroup
from hopro.permissions import IsHoproAuthenticated
from hopro.services.enrollment import get_initial_enrollment_prompt, submit_enrollment_sentence
from hopro.signals import get_or_create_profile


class UserConsentView(HoproViewMixin, APIView):
    """Record or withdraw voice_profile / model_improvement consent (Luat 91/2025)."""

    permission_classes = [IsHoproAuthenticated]

    def post(self, request):
        purpose = request.data.get("purpose")
        granted = request.data.get("granted")
        consent_version = str(request.data.get("consent_version") or "v1.0")[:64]

        if purpose not in (ConsentPurpose.VOICE_PROFILE, ConsentPurpose.MODEL_IMPROVEMENT):
            raise HoproAPIException(
                code="INVALID_CONSENT_PURPOSE",
                message="Invalid consent purpose.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(granted, bool):
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="'granted' must be a boolean.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()
        text_hash = hashlib.sha256(f"{purpose}:{consent_version}".encode()).hexdigest()

        if granted:
            record = ConsentRecord.objects.create(
                user=request.user,
                purpose=purpose,
                consent_version=consent_version,
                consent_text_hash=text_hash,
                granted_at=now,
                client_meta={"source": "hopro_web"},
            )
            log_hopro_event(
                "consent.granted",
                actor_id=request.user.id,
                target_id=record.id,
                purpose=purpose,
            )
            return Response(
                {
                    "id": str(record.id),
                    "purpose": record.purpose,
                    "consent_version": record.consent_version,
                    "granted_at": record.granted_at.isoformat(),
                },
                status=status.HTTP_201_CREATED,
            )

        # Explicit refusal or withdrawal recorded cleanly
        ConsentRecord.objects.filter(
            user=request.user,
            purpose=purpose,
            withdrawn_at__isnull=True,
        ).update(withdrawn_at=now)
        record = ConsentRecord.objects.create(
            user=request.user,
            purpose=purpose,
            consent_version=consent_version,
            consent_text_hash=text_hash,
            granted_at=now,
            withdrawn_at=now,
            client_meta={"source": "hopro_web", "declined": True},
        )
        log_hopro_event(
            "consent.declined",
            actor_id=request.user.id,
            target_id=record.id,
            purpose=purpose,
        )
        return Response(
            {
                "id": str(record.id),
                "purpose": record.purpose,
                "granted_at": record.granted_at.isoformat(),
                "withdrawn_at": record.withdrawn_at.isoformat(),
            },
            status=status.HTTP_201_CREATED,
        )


class EnrollmentNextSentenceView(HoproViewMixin, APIView):
    """Fetch the next uncompleted enrollment sentence (without target word hints)."""

    permission_classes = [IsHoproAuthenticated]

    def get(self, request):
        has_consent = ConsentRecord.objects.filter(
            user=request.user,
            purpose=ConsentPurpose.VOICE_PROFILE,
            withdrawn_at__isnull=True,
        ).exists()
        if not has_consent:
            raise HoproAPIException(
                code="CONSENT_REQUIRED",
                message="Voice profile consent is required before enrollment.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return Response(get_initial_enrollment_prompt(request.user), status=status.HTTP_200_OK)


class EnrollmentSentenceSubmitView(HoproViewMixin, APIView):
    """Submit recorded audio for one enrollment sentence."""

    permission_classes = [IsHoproAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, sentence_id: int):
        audio_file = request.FILES.get("audio")
        if audio_file is None:
            raise HoproAPIException(
                code="AUDIO_REQUIRED",
                message="Audio recording file is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        audio_bytes = audio_file.read()
        mime_type = getattr(audio_file, "content_type", "audio/wav") or "audio/wav"
        result = submit_enrollment_sentence(
            user=request.user,
            sentence_id=sentence_id,
            audio_bytes=audio_bytes,
            mime_type=mime_type,
        )
        return Response(result, status=status.HTTP_200_OK)


class VoiceProfileView(HoproViewMixin, APIView):
    """Self-only inspection and immediate permanent deletion of 13-group voice profile."""

    permission_classes = [IsHoproAuthenticated]

    def get(self, request):
        groups_by_id = {
            row.group_id: row
            for row in VoiceProfileGroup.objects.filter(user=request.user)
        }
        enrolled = len(groups_by_id) > 0
        groups_payload = []
        for gid in range(1, 14):
            meta = PHONETIC_GROUPS[gid]
            row = groups_by_id.get(gid)
            groups_payload.append(
                {
                    "group_id": gid,
                    "name": meta["name"],
                    "examples": meta["examples"],
                    "merged_count": row.merged_count if row else 0,
                    "measured_count": row.measured_count if row else 0,
                    "probability": round(row.probability, 4) if row else 0.5,
                }
            )
        return Response(
            {"enrolled": enrolled, "groups": groups_payload},
            status=status.HTTP_200_OK,
        )

    def delete(self, request):
        now = timezone.now()
        with transaction.atomic():
            deleted_count, _ = VoiceProfileGroup.objects.filter(user=request.user).delete()
            ConsentRecord.objects.filter(
                user=request.user,
                purpose=ConsentPurpose.VOICE_PROFILE,
                withdrawn_at__isnull=True,
            ).update(withdrawn_at=now)
            profile = get_or_create_profile(request.user)
            profile.enrollment_state = {}
            profile.save(update_fields=["enrollment_state", "updated_at"])

        log_hopro_event(
            "voice_profile.deleted",
            actor_id=request.user.id,
            deleted_rows=deleted_count,
        )
        return Response(
            {"deleted": True, "withdrawn_at": now.isoformat()},
            status=status.HTTP_200_OK,
        )
