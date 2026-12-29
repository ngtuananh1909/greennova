"""Admin governance APIs: terminology, learned queue, units, templates & retention (SPEC-E08)."""

import io
import uuid
from datetime import datetime, time

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from hopro.audit import log_hopro_event
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import (
    AudioDeletionAudit,
    HoproRole,
    LearnedReadingStatus,
    MeasurementUnit,
    MinutesTemplate,
    PendingLearnedReading,
    RetentionPolicy,
    TermCategory,
    TerminologyEntry,
)
from hopro.permissions import IsHoproAdmin, IsHoproAuthenticated
from hopro.services.exporter import validate_docx_template
from hopro.signals import get_or_create_profile


def _ensure_admin_or_organizer_read(user) -> None:
    role = get_or_create_profile(user).role
    if role not in (HoproRole.ADMIN, HoproRole.SECRETARY, HoproRole.CHAIR):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Permission denied.",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def _serialize_term(term: TerminologyEntry) -> dict:
    return {
        "id": str(term.id),
        "category": term.category,
        "canonical_text": term.canonical_text,
        "vi_readings": term.vi_readings,
        "en_readings": term.en_readings,
        "full_phrase": term.full_phrase,
        "learned_readings": term.learned_readings,
        "source": term.source,
        "deleted_at": term.deleted_at.isoformat() if term.deleted_at else None,
        "created_at": term.created_at.isoformat(),
    }


class TerminologyListCreateView(HoproViewMixin, APIView):
    """List (Admin/Secretary/Chair) or create (Admin only) BSR terminology entries."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsHoproAdmin()]
        return [IsHoproAuthenticated()]

    def get(self, request):
        _ensure_admin_or_organizer_read(request.user)
        queryset = TerminologyEntry.objects.filter(deleted_at__isnull=True)
        q = request.query_params.get("q", "").strip()
        if q:
            queryset = queryset.filter(
                Q(canonical_text__icontains=q) | Q(full_phrase__icontains=q)
            )
        results = [_serialize_term(t) for t in queryset]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)

    def post(self, request):
        canonical = str(request.data.get("canonical_text") or "").strip()
        if not canonical:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="canonical_text is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if TerminologyEntry.objects.filter(
            canonical_text__iexact=canonical,
            deleted_at__isnull=True,
        ).exists():
            raise HoproAPIException(
                code="DUPLICATE_TERM",
                message=f"Thuật ngữ '{canonical}' đã tồn tại.",
                status_code=status.HTTP_409_CONFLICT,
            )

        category = request.data.get("category") or TermCategory.LETTER_ACRONYM
        if category not in TermCategory.values:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Invalid term category.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        term = TerminologyEntry.objects.create(
            category=category,
            canonical_text=canonical,
            vi_readings=list(request.data.get("vi_readings") or []),
            en_readings=list(request.data.get("en_readings") or []),
            full_phrase=str(request.data.get("full_phrase") or ""),
            source=str(request.data.get("source") or "admin"),
            created_by=request.user,
        )
        log_hopro_event("admin.term.created", actor_id=request.user.id, target_id=term.id)
        return Response(_serialize_term(term), status=status.HTTP_201_CREATED)


class TerminologyDetailView(HoproViewMixin, APIView):
    """Update or soft-delete (for undo toast) a terminology entry (Admin only)."""

    permission_classes = [IsHoproAdmin]

    def put(self, request, term_id):
        term = get_object_or_404(TerminologyEntry, id=term_id, deleted_at__isnull=True)
        canonical = str(request.data.get("canonical_text") or term.canonical_text).strip()
        if (
            TerminologyEntry.objects.filter(canonical_text__iexact=canonical, deleted_at__isnull=True)
            .exclude(id=term.id)
            .exists()
        ):
            raise HoproAPIException(
                code="DUPLICATE_TERM",
                message=f"Thuật ngữ '{canonical}' đã tồn tại.",
                status_code=status.HTTP_409_CONFLICT,
            )

        term.canonical_text = canonical
        if "category" in request.data and request.data["category"] in TermCategory.values:
            term.category = request.data["category"]
        if "vi_readings" in request.data:
            term.vi_readings = list(request.data["vi_readings"] or [])
        if "en_readings" in request.data:
            term.en_readings = list(request.data["en_readings"] or [])
        if "full_phrase" in request.data:
            term.full_phrase = str(request.data["full_phrase"] or "")
        if "source" in request.data:
            term.source = str(request.data["source"] or "")
        term.save()
        return Response(_serialize_term(term), status=status.HTTP_200_OK)

    def delete(self, request, term_id):
        term = get_object_or_404(TerminologyEntry, id=term_id, deleted_at__isnull=True)
        term.deleted_at = timezone.now()
        term.save(update_fields=["deleted_at", "updated_at"])
        log_hopro_event("admin.term.deleted", actor_id=request.user.id, target_id=term.id)
        return Response({"id": str(term.id), "deleted": True}, status=status.HTTP_200_OK)


class TerminologyRestoreView(HoproViewMixin, APIView):
    """Restore a soft-deleted terminology entry (Undo toast)."""

    permission_classes = [IsHoproAdmin]

    def post(self, request, term_id):  # noqa: ARG002
        term = get_object_or_404(TerminologyEntry, id=term_id)
        if TerminologyEntry.objects.filter(
            canonical_text__iexact=term.canonical_text,
            deleted_at__isnull=True,
        ).exclude(id=term.id).exists():
            raise HoproAPIException(
                code="DUPLICATE_TERM",
                message="Another active entry with the same canonical text exists.",
                status_code=status.HTTP_409_CONFLICT,
            )
        term.deleted_at = None
        term.save(update_fields=["deleted_at", "updated_at"])
        return Response(_serialize_term(term), status=status.HTTP_200_OK)


class TerminologyImportExcelView(HoproViewMixin, APIView):
    """Bulk import terminology rows from an .xlsx workbook (Admin only)."""

    permission_classes = [IsHoproAdmin]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        uploaded = request.FILES.get("file")
        if uploaded is None:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Excel .xlsx file is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        try:
            import openpyxl

            wb = openpyxl.load_workbook(io.BytesIO(uploaded.read()), read_only=True, data_only=True)
        except Exception as exc:  # noqa: BLE001
            raise HoproAPIException(
                code="INVALID_EXCEL_FILE",
                message="Không thể đọc tệp Excel .xlsx.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

        sheet = wb.active
        imported = 0
        skipped = 0
        errors: list[str] = []

        for row_idx, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            if not row or not row[0]:
                continue
            canonical = str(row[0]).strip()
            if row_idx == 1 and canonical.lower() in ("canonical_text", "term", "thuật ngữ"):
                continue
            category = str(row[1]).strip() if len(row) > 1 and row[1] else TermCategory.LETTER_ACRONYM
            if category not in TermCategory.values:
                category = TermCategory.LETTER_ACRONYM
            vi_raw = str(row[2]).strip() if len(row) > 2 and row[2] else ""
            en_raw = str(row[3]).strip() if len(row) > 3 and row[3] else ""
            full_phrase = str(row[4]).strip() if len(row) > 4 and row[4] else ""

            if TerminologyEntry.objects.filter(
                canonical_text__iexact=canonical,
                deleted_at__isnull=True,
            ).exists():
                skipped += 1
                continue

            TerminologyEntry.objects.create(
                canonical_text=canonical,
                category=category,
                vi_readings=[x.strip() for x in vi_raw.split(",") if x.strip()],
                en_readings=[x.strip() for x in en_raw.split(",") if x.strip()],
                full_phrase=full_phrase,
                source="excel_import",
                created_by=request.user,
            )
            imported += 1

        return Response(
            {"imported": imported, "skipped": skipped, "errors": errors},
            status=status.HTTP_200_OK,
        )


class PendingLearnedReadingListView(HoproViewMixin, APIView):
    """Admin view of text-only pending learned readings (cach_doc_hoc_duoc)."""

    permission_classes = [IsHoproAdmin]

    def get(self, request):
        status_filter = request.query_params.get("status", LearnedReadingStatus.PENDING)
        rows = (
            PendingLearnedReading.objects.select_related("term")
            .filter(status=status_filter)
            .order_by("-hit_count", "-updated_at")
        )
        results = [
            {
                "id": str(r.id),
                "term_id": str(r.term_id),
                "term": r.term.canonical_text,
                "heard_syllables": r.heard_syllables,
                "hit_count": r.hit_count,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)


class PendingLearnedReadingApproveView(HoproViewMixin, APIView):
    """Approve pending learned reading and promote into thuat_ngu.learned_readings."""

    permission_classes = [IsHoproAdmin]

    def post(self, request, pending_id):
        pending = get_object_or_404(
            PendingLearnedReading.objects.select_related("term"),
            id=pending_id,
        )
        with transaction.atomic():
            term = pending.term
            learned = list(term.learned_readings or [])
            if pending.heard_syllables not in learned:
                learned.append(pending.heard_syllables)
                term.learned_readings = learned
                term.save(update_fields=["learned_readings", "updated_at"])
            pending.status = LearnedReadingStatus.APPROVED
            pending.reviewed_by = request.user
            pending.reviewed_at = timezone.now()
            pending.save(update_fields=["status", "reviewed_by", "reviewed_at", "updated_at"])

        log_hopro_event("admin.learned_reading.approved", actor_id=request.user.id, target_id=pending.id)
        return Response({"id": str(pending.id), "status": pending.status}, status=status.HTTP_200_OK)


class PendingLearnedReadingRejectView(HoproViewMixin, APIView):
    """Reject and permanently delete a pending learned reading row."""

    permission_classes = [IsHoproAdmin]

    def post(self, request, pending_id):
        pending = get_object_or_404(PendingLearnedReading, id=pending_id)
        target_id = pending.id
        pending.delete()
        log_hopro_event("admin.learned_reading.rejected", actor_id=request.user.id, target_id=target_id)
        return Response({"deleted": True, "status": "rejected"}, status=status.HTTP_200_OK)


class MeasurementUnitListCreateView(HoproViewMixin, APIView):
    """List (Admin/Secretary/Chair) or create (Admin) measurement units (don_vi_do)."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsHoproAdmin()]
        return [IsHoproAuthenticated()]

    def get(self, request):
        _ensure_admin_or_organizer_read(request.user)
        results = [
            {
                "id": str(u.id),
                "symbol": u.symbol,
                "spoken_forms": u.spoken_forms,
                "is_active": u.is_active,
            }
            for u in MeasurementUnit.objects.all()
        ]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)

    def post(self, request):
        symbol = str(request.data.get("symbol") or "").strip()
        if not symbol:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="symbol is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if MeasurementUnit.objects.filter(symbol__iexact=symbol).exists():
            raise HoproAPIException(
                code="DUPLICATE_UNIT",
                message=f"Đơn vị '{symbol}' đã tồn tại.",
                status_code=status.HTTP_409_CONFLICT,
            )
        unit = MeasurementUnit.objects.create(
            symbol=symbol,
            spoken_forms=list(request.data.get("spoken_forms") or [symbol.lower()]),
            is_active=bool(request.data.get("is_active", True)),
        )
        return Response(
            {
                "id": str(unit.id),
                "symbol": unit.symbol,
                "spoken_forms": unit.spoken_forms,
                "is_active": unit.is_active,
            },
            status=status.HTTP_201_CREATED,
        )


class MeasurementUnitDetailView(HoproViewMixin, APIView):
    """Update or delete a measurement unit (Admin only)."""

    permission_classes = [IsHoproAdmin]

    def put(self, request, unit_id):
        unit = get_object_or_404(MeasurementUnit, id=unit_id)
        if "symbol" in request.data:
            new_symbol = str(request.data["symbol"] or "").strip()
            if not new_symbol:
                raise HoproAPIException(
                    code="VALIDATION_ERROR",
                    message="symbol cannot be empty.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if MeasurementUnit.objects.filter(symbol__iexact=new_symbol).exclude(pk=unit.pk).exists():
                raise HoproAPIException(
                    code="DUPLICATE_UNIT",
                    message=f"Đơn vị '{new_symbol}' đã tồn tại.",
                    status_code=status.HTTP_409_CONFLICT,
                )
            unit.symbol = new_symbol
        if "spoken_forms" in request.data:
            unit.spoken_forms = list(request.data["spoken_forms"] or [])
        if "is_active" in request.data:
            unit.is_active = bool(request.data["is_active"])
        unit.save()
        return Response(
            {
                "id": str(unit.id),
                "symbol": unit.symbol,
                "spoken_forms": unit.spoken_forms,
                "is_active": unit.is_active,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, unit_id):  # noqa: ARG002
        unit = get_object_or_404(MeasurementUnit, id=unit_id)
        unit.delete()
        return Response({"deleted": True}, status=status.HTTP_200_OK)


class MinutesTemplateListCreateView(HoproViewMixin, APIView):
    """List or upload & validate Word .docx minutes templates."""

    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsHoproAdmin()]
        return [IsHoproAuthenticated()]

    def get(self, request):
        _ensure_admin_or_organizer_read(request.user)
        results = [
            {
                "id": str(t.id),
                "name": t.name,
                "placeholders_valid": t.placeholders_valid,
                "validation_report": t.validation_report,
                "is_active": t.is_active,
                "created_at": t.created_at.isoformat(),
            }
            for t in MinutesTemplate.objects.all()
        ]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)

    def post(self, request):
        uploaded = request.FILES.get("file")
        if uploaded is None:
            raise HoproAPIException(
                code="INVALID_TEMPLATE",
                message="Template .docx file is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        raw_bytes = uploaded.read()
        is_valid, report = validate_docx_template(raw_bytes)
        if not is_valid:
            raise HoproAPIException(
                code="INVALID_TEMPLATE",
                message="Mẫu biên bản không hợp lệ hoặc thiếu trường bắt buộc.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details=report,
            )

        tpl_id = uuid.uuid4()
        file_key = f"hopro/templates/{tpl_id}.docx"
        try:
            default_storage.save(file_key, ContentFile(raw_bytes))
        except Exception:  # noqa: BLE001
            pass

        name = str(request.data.get("name") or uploaded.name or "Template")[:255]
        tpl = MinutesTemplate.objects.create(
            id=tpl_id,
            name=name,
            file_key=file_key,
            placeholders_valid=True,
            validation_report=report,
            is_active=not MinutesTemplate.objects.filter(is_active=True).exists(),
            uploaded_by=request.user,
        )
        log_hopro_event("admin.template.uploaded", actor_id=request.user.id, target_id=tpl.id)
        return Response(
            {
                "id": str(tpl.id),
                "name": tpl.name,
                "placeholders_valid": tpl.placeholders_valid,
                "validation_report": tpl.validation_report,
                "is_active": tpl.is_active,
            },
            status=status.HTTP_201_CREATED,
        )


class MinutesTemplateDetailView(HoproViewMixin, APIView):
    """Delete an inactive minutes template (Admin only)."""

    permission_classes = [IsHoproAdmin]

    def delete(self, request, template_id):  # noqa: ARG002
        tpl = get_object_or_404(MinutesTemplate, id=template_id)
        if tpl.is_active:
            raise HoproAPIException(
                code="TEMPLATE_ACTIVE",
                message="Không thể xóa mẫu biên bản đang được kích hoạt.",
                status_code=status.HTTP_409_CONFLICT,
            )
        tpl.delete()
        return Response({"deleted": True}, status=status.HTTP_200_OK)


class MinutesTemplateActivateView(HoproViewMixin, APIView):
    """Activate a validated minutes template (Admin only)."""

    permission_classes = [IsHoproAdmin]

    def post(self, request, template_id):
        tpl = get_object_or_404(MinutesTemplate, id=template_id)
        if not tpl.placeholders_valid:
            raise HoproAPIException(
                code="INVALID_TEMPLATE",
                message="Cannot activate a template missing required placeholders.",
                status_code=status.HTTP_400_BAD_REQUEST,
                details=tpl.validation_report,
            )
        with transaction.atomic():
            MinutesTemplate.objects.update(is_active=False)
            tpl.is_active = True
            tpl.save(update_fields=["is_active"])
        log_hopro_event("admin.template.activated", actor_id=request.user.id, target_id=tpl.id)
        return Response({"id": str(tpl.id), "is_active": True}, status=status.HTTP_200_OK)


class RetentionPolicyView(HoproViewMixin, APIView):
    """Read (Admin/Secretary/Chair) or update (Admin only) audio retention policy."""

    def get_permissions(self):
        if self.request.method == "PUT":
            return [IsHoproAdmin()]
        return [IsHoproAuthenticated()]

    def get(self, request):
        _ensure_admin_or_organizer_read(request.user)
        policy = RetentionPolicy.get_solo()
        return Response(
            {
                "default_retention_days": policy.default_retention_days,
                "allow_secretary_override": policy.allow_secretary_override,
                "updated_at": policy.updated_at.isoformat(),
            },
            status=status.HTTP_200_OK,
        )

    def put(self, request):
        days = request.data.get("default_retention_days")
        if days not in (3, 7, 14):
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="default_retention_days must be 3, 7, or 14.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        policy = RetentionPolicy.get_solo()
        policy.default_retention_days = int(days)
        if "allow_secretary_override" in request.data:
            policy.allow_secretary_override = bool(request.data["allow_secretary_override"])
        policy.updated_by = request.user
        policy.save()
        log_hopro_event(
            "admin.retention.updated",
            actor_id=request.user.id,
            days=policy.default_retention_days,
            override=policy.allow_secretary_override,
        )
        return Response(
            {
                "default_retention_days": policy.default_retention_days,
                "allow_secretary_override": policy.allow_secretary_override,
                "updated_at": policy.updated_at.isoformat(),
            },
            status=status.HTTP_200_OK,
        )


def _parse_audit_bound(raw_value: str, *, is_end: bool) -> datetime:
    """Parse an ISO-8601 datetime or date query parameter or raise 400 INVALID_DATE."""
    dt = parse_datetime(raw_value)
    if dt is not None:
        if timezone.is_naive(dt):
            dt = timezone.make_aware(dt, timezone.get_current_timezone())
        return dt
    d = parse_date(raw_value)
    if d is not None:
        combined = datetime.combine(d, time.max if is_end else time.min)
        return timezone.make_aware(combined, timezone.get_current_timezone())
    raise HoproAPIException(
        code="INVALID_DATE",
        message="Tham số ngày/giờ không hợp lệ (dùng định dạng ISO 8601).",
        status_code=status.HTTP_400_BAD_REQUEST,
    )


class AudioDeletionAuditListView(HoproViewMixin, APIView):
    """Admin-only read of immutable content-free audio deletion audit logs."""

    permission_classes = [IsHoproAdmin]

    def get(self, request):
        queryset = AudioDeletionAudit.objects.all()
        from_raw = request.query_params.get("from")
        to_raw = request.query_params.get("to")
        if from_raw:
            queryset = queryset.filter(executed_at__gte=_parse_audit_bound(from_raw, is_end=False))
        if to_raw:
            queryset = queryset.filter(executed_at__lte=_parse_audit_bound(to_raw, is_end=True))

        results = [
            {
                "id": str(row.id),
                "meeting_id": str(row.meeting_id),
                "audio_id": str(row.audio_id),
                "file_key": row.file_key,
                "scheduled_delete_at": row.scheduled_delete_at.isoformat(),
                "executed_at": row.executed_at.isoformat(),
                "outcome": row.outcome,
                "error_code": row.error_code,
            }
            for row in queryset[:200]
        ]
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)
