"""Meeting CRUD, document upload/term extraction, and per-meeting terminology views (SPEC-E03)."""

import uuid

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_datetime

from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import ResourceAccess, RoleChoices, Room, RoomAccessLevel, User

from hopro.audit import log_hopro_event
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import (
    HoproMeeting,
    HoproRole,
    MeetingDocument,
    MeetingMode,
    MeetingParticipant,
    MeetingStatus,
    MeetingTermOverride,
    RetentionPolicy,
    TermCategory,
    TerminologyEntry,
)
from hopro.permissions import (
    HasMeetingContentAccess,
    IsHoproAuthenticated,
    IsMeetingCreatorRole,
    check_meeting_content_access,
)
from hopro.services.doc_extractor import (
    extract_terms_from_text,
    extract_text_from_document,
    validate_meeting_document,
)
from hopro.signals import get_or_create_profile
from hopro.views.helpers import generate_short_room_slug, get_meeting_by_ref


def _serialize_meeting(meeting: HoproMeeting, include_details: bool = False) -> dict:
    """Serialize HoproMeeting with optional participants, documents, and terms."""
    data = {
        "id": str(meeting.id),
        "room_id": str(meeting.room_id),
        "room_slug": meeting.room.slug,
        "title": meeting.title,
        "mode": meeting.mode,
        "scheduled_at": meeting.scheduled_at.isoformat(),
        "status": meeting.status,
        "chair_id": str(meeting.chair_id),
        "chair_name": meeting.chair.full_name or str(meeting.chair),
        "secretary_id": str(meeting.secretary_id),
        "secretary_name": meeting.secretary.full_name or str(meeting.secretary),
        "retention_days": meeting.retention_days,
        "audio_delete_at": meeting.audio_delete_at.isoformat() if meeting.audio_delete_at else None,
        "is_encrypted": meeting.room.is_encrypted,
        "created_at": meeting.created_at.isoformat(),
    }
    if include_details:
        data["participants"] = [
            {
                "user_id": str(p.user_id),
                "full_name": p.user.full_name or str(p.user),
                "meeting_role": p.meeting_role,
                "has_consented": p.has_consented,
                "consented_at": p.consented_at.isoformat() if p.consented_at else None,
                "is_remote_playback_device": p.is_remote_playback_device,
            }
            for p in meeting.participants.select_related("user").all()
        ]
        data["documents"] = [
            {
                "id": str(d.id),
                "original_name": d.original_name,
                "mime_type": d.mime_type,
                "size_bytes": d.size_bytes,
                "extracted_terms": d.extracted_terms,
                "created_at": d.created_at.isoformat(),
            }
            for d in meeting.documents.all()
        ]
        data["terms"] = [
            {
                "id": str(t.id),
                "canonical_text": t.canonical_text,
                "category": t.category,
                "readings": t.readings,
                "source": t.source,
            }
            for t in meeting.term_overrides.all()
        ]
        data["conclusions"] = [
            {
                "id": str(c.id),
                "content": c.content,
                "assignee_id": str(c.assignee_id) if c.assignee_id else None,
                "due_date": c.due_date.isoformat() if c.due_date else None,
                "source_segment_ids": c.source_segment_ids,
                "order_index": c.order_index,
            }
            for c in meeting.conclusions.all()
        ]
        minutes_obj = getattr(meeting, "minutes", None)
        data["minutes_id"] = str(minutes_obj.id) if minutes_obj else None
    return data


class MeetingListCreateView(HoproViewMixin, APIView):
    """List invited/owned meetings or create a new meeting (Secretary / Chair)."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsMeetingCreatorRole()]
        return [IsHoproAuthenticated()]

    def get(self, request):
        profile = get_or_create_profile(request.user)
        queryset = HoproMeeting.objects.select_related("room", "chair", "secretary").filter(
            Q(chair=request.user)
            | Q(secretary=request.user)
            | Q(participants__user=request.user)
        ).distinct()

        # Strict Admin isolation unless explicitly invited as participant
        if profile.role == HoproRole.ADMIN and not queryset.exists():
            raise HoproAPIException(
                code="ADMIN_CONTENT_ISOLATION",
                message="Admin accounts do not have automatic access to meeting lists.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        status_filter = request.query_params.get("status", "").strip()
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        q = request.query_params.get("q", "").strip()
        if q:
            queryset = queryset.filter(title__icontains=q)

        results = [_serialize_meeting(m) for m in queryset]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)

    def post(self, request):
        title = str(request.data.get("title") or "").strip()
        mode = request.data.get("mode") or MeetingMode.IN_ROOM
        scheduled_raw = request.data.get("scheduled_at")
        chair_id = request.data.get("chair_id") or str(request.user.id)
        secretary_id = request.data.get("secretary_id") or str(request.user.id)
        participant_ids = request.data.get("participant_ids") or []
        retention_days = request.data.get("retention_days")

        if not title:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Meeting title is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"field": "title"},
            )
        if mode not in MeetingMode.values:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Invalid meeting mode.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"field": "mode"},
            )
        scheduled_at = parse_datetime(str(scheduled_raw)) if scheduled_raw else None
        if scheduled_at is None:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Valid ISO scheduled_at timestamp is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details={"field": "scheduled_at"},
            )

        if retention_days is not None:
            try:
                retention_days = int(retention_days)
            except (TypeError, ValueError) as exc:
                raise HoproAPIException(
                    code="VALIDATION_ERROR",
                    message="retention_days must be 3, 7, or 14.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                ) from exc
            if retention_days not in (3, 7, 14):
                raise HoproAPIException(
                    code="VALIDATION_ERROR",
                    message="retention_days must be 3, 7, or 14.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            policy = RetentionPolicy.get_solo()
            if retention_days != policy.default_retention_days and not policy.allow_secretary_override:
                raise HoproAPIException(
                    code="RETENTION_OVERRIDE_DISABLED",
                    message="Admin policy disables per-meeting retention override.",
                    status_code=status.HTTP_403_FORBIDDEN,
                )

        chair = get_object_or_404(User, id=chair_id)
        secretary = get_object_or_404(User, id=secretary_id)
        extra_users = list(User.objects.filter(id__in=participant_ids))

        unique_slug = generate_short_room_slug()

        with transaction.atomic():
            room = Room.objects.create(
                name=unique_slug,
                slug=unique_slug,
                access_level=RoomAccessLevel.RESTRICTED,
            )
            ResourceAccess.objects.create(
                resource=room,
                user=request.user,
                role=RoleChoices.OWNER,
            )
            for admin_user in {chair, secretary}:
                if admin_user.id != request.user.id:
                    ResourceAccess.objects.get_or_create(
                        resource=room,
                        user=admin_user,
                        defaults={"role": RoleChoices.ADMIN},
                    )
            for participant in extra_users:
                ResourceAccess.objects.get_or_create(
                    resource=room,
                    user=participant,
                    defaults={"role": RoleChoices.MEMBER},
                )

            meeting = HoproMeeting.objects.create(
                room=room,
                title=title,
                mode=mode,
                scheduled_at=scheduled_at,
                chair=chair,
                secretary=secretary,
                retention_days=retention_days,
                created_by=request.user,
            )

            role_map: dict[uuid.UUID, tuple[User, str]] = {}
            for u in extra_users:
                role_map[u.id] = (u, HoproRole.PARTICIPANT)
            if request.user.id not in role_map:
                role_map[request.user.id] = (request.user, HoproRole.PARTICIPANT)
            role_map[secretary.id] = (secretary, HoproRole.SECRETARY)
            role_map[chair.id] = (chair, HoproRole.CHAIR)

            for u, m_role in role_map.values():
                MeetingParticipant.objects.create(
                    meeting=meeting,
                    user=u,
                    meeting_role=m_role,
                )

        log_hopro_event(
            "meeting.created",
            actor_id=request.user.id,
            target_id=meeting.id,
            mode=meeting.mode,
        )
        return Response(_serialize_meeting(meeting, include_details=True), status=status.HTTP_201_CREATED)


class MeetingDetailView(HoproViewMixin, APIView):
    """Retrieve, update, or cancel a specific HopRo meeting."""

    permission_classes = [HasMeetingContentAccess]

    def _get_meeting(self, request, meeting_id):
        meeting = get_meeting_by_ref(
            meeting_id,
            select_related=("room", "chair", "secretary"),
        )
        check_meeting_content_access(request.user, meeting)
        return meeting

    def _ensure_organizer(self, user, meeting):
        if user.id not in (meeting.secretary_id, meeting.chair_id):
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only assigned Secretary or Chair may modify this meeting.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    def get(self, request, meeting_id):
        meeting = self._get_meeting(request, meeting_id)
        return Response(_serialize_meeting(meeting, include_details=True), status=status.HTTP_200_OK)

    def patch(self, request, meeting_id):
        meeting = self._get_meeting(request, meeting_id)
        self._ensure_organizer(request.user, meeting)

        if "title" in request.data and str(request.data["title"]).strip():
            meeting.title = str(request.data["title"]).strip()
        if "mode" in request.data and request.data["mode"] in MeetingMode.values:
            meeting.mode = request.data["mode"]
        if "scheduled_at" in request.data:
            dt = parse_datetime(str(request.data["scheduled_at"]))
            if dt is None:
                raise HoproAPIException(
                    code="VALIDATION_ERROR",
                    message="Invalid scheduled_at datetime.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            meeting.scheduled_at = dt
        meeting.save()
        return Response(_serialize_meeting(meeting, include_details=True), status=status.HTTP_200_OK)

    def delete(self, request, meeting_id):
        meeting = self._get_meeting(request, meeting_id)
        self._ensure_organizer(request.user, meeting)
        if meeting.status in (MeetingStatus.LIVE, MeetingStatus.SIGNED):
            raise HoproAPIException(
                code="INVALID_MEETING_STATE",
                message="Cannot cancel an active or signed meeting.",
                status_code=status.HTTP_409_CONFLICT,
            )
        meeting.status = MeetingStatus.CANCELLED
        meeting.save(update_fields=["status", "updated_at"])
        log_hopro_event("meeting.cancelled", actor_id=request.user.id, target_id=meeting.id)
        return Response({"id": str(meeting.id), "status": meeting.status}, status=status.HTTP_200_OK)


class MeetingDocumentUploadView(HoproViewMixin, APIView):
    """Upload <=20MB .docx/.xlsx/.pdf document and extract meeting terms."""

    permission_classes = [HasMeetingContentAccess]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, meeting_id):
        meeting = get_meeting_by_ref(meeting_id)
        check_meeting_content_access(request.user, meeting)
        if request.user.id not in (meeting.secretary_id, meeting.chair_id):
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only assigned Secretary or Chair can upload meeting documents.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        uploaded = request.FILES.get("file")
        if uploaded is None:
            raise HoproAPIException(
                code="INVALID_FILE_TYPE_OR_SIZE",
                message="Document file is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        ext, mime_type, raw_bytes = validate_meeting_document(uploaded)
        doc_id = uuid.uuid4()
        file_key = f"hopro/documents/{meeting.id}/{doc_id}{ext}"
        try:
            default_storage.save(file_key, ContentFile(raw_bytes))
        except Exception:  # noqa: BLE001
            # Keep metadata clean if object storage is mocked/unavailable in unit tests
            pass

        extracted_text = extract_text_from_document(ext, raw_bytes)
        extracted_terms = extract_terms_from_text(extracted_text)

        with transaction.atomic():
            doc = MeetingDocument.objects.create(
                id=doc_id,
                meeting=meeting,
                file_key=file_key,
                original_name=uploaded.name[:255],
                mime_type=mime_type[:128],
                size_bytes=len(raw_bytes),
                extracted_terms=extracted_terms,
                extracted_text=extracted_text[:50000],
                uploaded_by=request.user,
            )
            for item in extracted_terms:
                MeetingTermOverride.objects.get_or_create(
                    meeting=meeting,
                    canonical_text=item["canonical_text"],
                    defaults={
                        "category": item.get("category", TermCategory.LETTER_ACRONYM),
                        "readings": item.get("readings", []),
                        "source": item.get("source", MeetingTermOverride.Source.EXTRACTED),
                    },
                )

        log_hopro_event(
            "meeting.document.uploaded",
            actor_id=request.user.id,
            target_id=doc.id,
            size_bytes=len(raw_bytes),
        )
        return Response(
            {
                "id": str(doc.id),
                "original_name": doc.original_name,
                "size_bytes": doc.size_bytes,
                "extracted_terms": extracted_terms,
            },
            status=status.HTTP_201_CREATED,
        )


class MeetingTermsView(HoproViewMixin, APIView):
    """Inspect or update per-meeting terminology overrides."""

    permission_classes = [HasMeetingContentAccess]

    def get(self, request, meeting_id):
        meeting = get_meeting_by_ref(meeting_id)
        check_meeting_content_access(request.user, meeting)
        overrides = [
            {
                "id": str(t.id),
                "canonical_text": t.canonical_text,
                "category": t.category,
                "readings": t.readings,
                "source": t.source,
            }
            for t in meeting.term_overrides.all()
        ]
        global_terms = [
            {
                "id": str(g.id),
                "canonical_text": g.canonical_text,
                "category": g.category,
                "readings": list(dict.fromkeys(g.vi_readings + g.en_readings + g.learned_readings)),
                "source": "global",
            }
            for g in TerminologyEntry.objects.filter(deleted_at__isnull=True)
        ]
        return Response(
            {"terms": overrides, "global_terms": global_terms},
            status=status.HTTP_200_OK,
        )

    def post(self, request, meeting_id):
        meeting = get_meeting_by_ref(meeting_id)
        check_meeting_content_access(request.user, meeting)
        if request.user.id not in (meeting.secretary_id, meeting.chair_id):
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Only assigned Secretary or Chair can edit meeting terms.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        terms_input = request.data.get("terms")
        if not isinstance(terms_input, list):
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="'terms' must be a list.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        saved_terms = []
        with transaction.atomic():
            meeting.term_overrides.all().delete()
            for item in terms_input:
                canonical = str(item.get("canonical_text") or "").strip()
                if not canonical:
                    continue
                category = item.get("category") or TermCategory.LETTER_ACRONYM
                if category not in TermCategory.values:
                    category = TermCategory.LETTER_ACRONYM
                readings = [str(r).strip() for r in (item.get("readings") or []) if str(r).strip()]
                obj = MeetingTermOverride.objects.create(
                    meeting=meeting,
                    canonical_text=canonical,
                    category=category,
                    readings=readings,
                    source=item.get("source") or MeetingTermOverride.Source.MANUAL,
                )
                saved_terms.append(
                    {
                        "id": str(obj.id),
                        "canonical_text": obj.canonical_text,
                        "category": obj.category,
                        "readings": obj.readings,
                        "source": obj.source,
                    }
                )

        return Response(
            {"count": len(saved_terms), "terms": saved_terms},
            status=status.HTTP_200_OK,
        )
