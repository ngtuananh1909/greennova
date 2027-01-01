"""HopRo admin governance: terminology, Excel import, units, templates, retention & audit."""

import io
import uuid
from datetime import UTC, datetime
from typing import Any

from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from openpyxl import load_workbook
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_db, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import require_hopro_admin
from app.models.core import User
from app.models.hopro import (
    AudioDeletionAudit,
    HoproAuditLog,
    LearnedReadingStatus,
    MeasurementUnit,
    MinutesTemplate,
    PendingLearnedReading,
    RetentionPolicy,
    TermCategory,
    TerminologyEntry,
)
from app.services.hopro_audit import log_hopro_event
from app.services.hopro_domain import validate_docx_template
from app.services.s3 import S3StorageService

router = APIRouter(tags=["hopro-admin"])


class TermCreateIn(BaseModel):
    canonical_text: str = Field(min_length=1, max_length=255)
    vi_readings: list[str] = Field(default_factory=list)
    en_readings: list[str] = Field(default_factory=list)
    full_phrase: str = ""
    category: str = Field(default=TermCategory.LETTER_ACRONYM.value)
    source: str = ""


class TermPatchIn(BaseModel):
    canonical_text: str | None = Field(default=None, min_length=1, max_length=255)
    vi_readings: list[str] | None = None
    en_readings: list[str] | None = None
    full_phrase: str | None = None
    category: str | None = None
    source: str | None = None


class UnitIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=64)
    spoken_forms: list[str] = Field(default_factory=list)
    is_active: bool = True


class UnitPatchIn(BaseModel):
    symbol: str | None = Field(default=None, min_length=1, max_length=64)
    spoken_forms: list[str] | None = None
    is_active: bool | None = None


class RetentionPatchIn(BaseModel):
    default_retention_days: int
    allow_secretary_override: bool | None = None


def _serialize_term(term: TerminologyEntry) -> dict[str, Any]:
    return {
        "id": str(term.id),
        "canonical_text": term.canonical_text,
        "category": term.category,
        "vi_readings": list(term.vi_readings or []),
        "en_readings": list(term.en_readings or []),
        "full_phrase": term.full_phrase,
        "learned_readings": list(term.learned_readings or []),
        "source": term.source,
        "is_active": term.deleted_at is None,
        "deleted_at": term.deleted_at.isoformat() if term.deleted_at else None,
        "created_at": term.created_at.isoformat(),
    }


def _serialize_unit(unit: MeasurementUnit) -> dict[str, Any]:
    return {
        "id": str(unit.id),
        "symbol": unit.symbol,
        "spoken_forms": list(unit.spoken_forms or []),
        "is_active": unit.is_active,
    }


def _serialize_template(tpl: MinutesTemplate) -> dict[str, Any]:
    return {
        "id": str(tpl.id),
        "name": tpl.name,
        "file_key": tpl.file_key,
        "placeholders_valid": tpl.placeholders_valid,
        "validation_report": dict(tpl.validation_report or {}),
        "is_active": tpl.is_active,
        "created_at": tpl.created_at.isoformat(),
    }


@router.get("/terms/")
async def list_terminology(
    include_deleted: bool = Query(default=False),
    search: str = Query(default=""),
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List global HopRo terminology dictionary entries."""
    stmt = select(TerminologyEntry)
    if not include_deleted:
        stmt = stmt.where(TerminologyEntry.deleted_at.is_(None))
    if search.strip():
        stmt = stmt.where(TerminologyEntry.canonical_text.ilike(f"%{search.strip()}%"))
    rows = (await db.execute(stmt.order_by(TerminologyEntry.canonical_text))).scalars().all()
    return {"count": len(rows), "results": [_serialize_term(t) for t in rows]}


@router.post(
    "/terms/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_terminology(
    payload: TermCreateIn,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Create a global terminology dictionary entry."""
    valid_categories = {c.value for c in TermCategory}
    if payload.category not in valid_categories:
        raise HoproAPIException(
            code="INVALID_CATEGORY",
            message="Invalid terminology category.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    existing = (
        await db.execute(
            select(TerminologyEntry).where(
                TerminologyEntry.deleted_at.is_(None),
                func.lower(TerminologyEntry.canonical_text)
                == payload.canonical_text.strip().lower(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HoproAPIException(
            code="DUPLICATE_TERM",
            message="A terminology entry with this canonical_text already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    term = TerminologyEntry(
        canonical_text=payload.canonical_text.strip(),
        vi_readings=[s.strip() for s in payload.vi_readings if s.strip()],
        en_readings=[s.strip() for s in payload.en_readings if s.strip()],
        full_phrase=payload.full_phrase.strip(),
        category=payload.category,
        source=payload.source.strip(),
        created_by_id=admin.id,
    )
    db.add(term)
    await db.flush()
    await log_hopro_event(
        db,
        "admin.term_created",
        actor_user_id=admin.id,
        target_type="terminology",
        target_id=term.id,
        commit=True,
    )
    return _serialize_term(term)


@router.patch("/terms/{term_id}/", dependencies=[Depends(verify_csrf)])
async def update_terminology(
    term_id: uuid.UUID,
    payload: TermPatchIn,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Update a terminology entry."""
    term = (
        await db.execute(select(TerminologyEntry).where(TerminologyEntry.id == term_id))
    ).scalar_one_or_none()
    if term is None:
        raise HoproAPIException(
            code="NOT_FOUND", message="Term not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if payload.canonical_text is not None:
        term.canonical_text = payload.canonical_text.strip()
    if payload.vi_readings is not None:
        term.vi_readings = [s.strip() for s in payload.vi_readings if s.strip()]
    if payload.en_readings is not None:
        term.en_readings = [s.strip() for s in payload.en_readings if s.strip()]
    if payload.full_phrase is not None:
        term.full_phrase = payload.full_phrase.strip()
    if payload.source is not None:
        term.source = payload.source.strip()
    if payload.category is not None:
        if payload.category not in {c.value for c in TermCategory}:
            raise HoproAPIException(
                code="INVALID_CATEGORY",
                message="Invalid category.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        term.category = payload.category
    await log_hopro_event(
        db,
        "admin.term_updated",
        actor_user_id=admin.id,
        target_type="terminology",
        target_id=term.id,
        commit=True,
    )
    return _serialize_term(term)


@router.delete("/terms/{term_id}/", dependencies=[Depends(verify_csrf)])
async def soft_delete_terminology(
    term_id: uuid.UUID,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Soft-delete a terminology entry."""
    term = (
        await db.execute(select(TerminologyEntry).where(TerminologyEntry.id == term_id))
    ).scalar_one_or_none()
    if term is None:
        raise HoproAPIException(
            code="NOT_FOUND", message="Term not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    term.deleted_at = datetime.now(UTC)
    await log_hopro_event(
        db,
        "admin.term_deleted",
        actor_user_id=admin.id,
        target_type="terminology",
        target_id=term.id,
        commit=True,
    )
    return _serialize_term(term)


@router.post("/terms/{term_id}/restore/", dependencies=[Depends(verify_csrf)])
async def restore_terminology(
    term_id: uuid.UUID,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Restore a soft-deleted terminology entry."""
    term = (
        await db.execute(select(TerminologyEntry).where(TerminologyEntry.id == term_id))
    ).scalar_one_or_none()
    if term is None:
        raise HoproAPIException(
            code="NOT_FOUND", message="Term not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    term.deleted_at = None
    await log_hopro_event(
        db,
        "admin.term_restored",
        actor_user_id=admin.id,
        target_type="terminology",
        target_id=term.id,
        commit=True,
    )
    return _serialize_term(term)


@router.post("/terms/import-excel/", dependencies=[Depends(verify_csrf)])
async def import_terminology_excel(
    file: UploadFile = File(...),
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Import or upsert global terminology rows from an .xlsx workbook."""
    filename = (file.filename or "").lower()
    if not filename.endswith(".xlsx"):
        raise HoproAPIException(
            code="INVALID_FILE",
            message="Excel import requires an .xlsx file.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    raw = await file.read()
    try:
        wb = load_workbook(filename=io.BytesIO(raw), read_only=True, data_only=True)
    except Exception as exc:
        raise HoproAPIException(
            code="INVALID_EXCEL",
            message=f"Could not parse Excel workbook: {exc}",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    ws = wb.active
    created_count = 0
    updated_count = 0
    valid_categories = {c.value for c in TermCategory}

    for row in ws.iter_rows(min_row=2, values_only=True):
        if not row or not row[0]:
            continue
        canonical = str(row[0]).strip()
        if not canonical:
            continue
        readings_raw = str(row[1] or "") if len(row) > 1 else ""
        vi_readings = [s.strip() for s in readings_raw.split(",") if s.strip()]
        default_cat = TermCategory.LETTER_ACRONYM.value
        cat = str(row[2] or default_cat).strip() if len(row) > 2 else default_cat
        if cat not in valid_categories:
            cat = default_cat

        existing = (
            await db.execute(
                select(TerminologyEntry).where(
                    func.lower(TerminologyEntry.canonical_text) == canonical.lower()
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                TerminologyEntry(
                    canonical_text=canonical,
                    vi_readings=vi_readings,
                    category=cat,
                    source="excel_import",
                    created_by_id=admin.id,
                )
            )
            created_count += 1
        else:
            existing.vi_readings = sorted(set(existing.vi_readings or []).union(vi_readings))
            existing.category = cat
            existing.deleted_at = None
            updated_count += 1

    await log_hopro_event(
        db,
        "admin.terms_imported_excel",
        actor_user_id=admin.id,
        target_type="terminology",
        commit=True,
        created_count=created_count,
        updated_count=updated_count,
    )
    return {"created": created_count, "updated": updated_count}


@router.get("/terms/pending/")
async def list_pending_learned_readings(
    status_filter: str = Query(default=LearnedReadingStatus.PENDING.value, alias="status"),
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List speaker-submitted custom learned readings awaiting admin review."""
    rows = (
        await db.execute(
            select(PendingLearnedReading)
            .where(PendingLearnedReading.status == status_filter)
            .order_by(PendingLearnedReading.created_at.desc())
        )
    ).scalars().all()
    return {
        "count": len(rows),
        "results": [
            {
                "id": str(r.id),
                "term_id": str(r.term_id),
                "heard_syllables": r.heard_syllables,
                "hit_count": r.hit_count,
                "status": r.status,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.post("/terms/pending/{pending_id}/approve/", dependencies=[Depends(verify_csrf)])
async def approve_pending_learned_reading(
    pending_id: uuid.UUID,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Approve a learned reading and promote it into `TerminologyEntry.learned_readings`."""
    item = (
        await db.execute(
            select(PendingLearnedReading).where(PendingLearnedReading.id == pending_id)
        )
    ).scalar_one_or_none()
    if item is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Pending learned reading not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    item.status = LearnedReadingStatus.APPROVED.value
    item.reviewed_by_id = admin.id
    item.reviewed_at = datetime.now(UTC)

    term = (
        await db.execute(select(TerminologyEntry).where(TerminologyEntry.id == item.term_id))
    ).scalar_one_or_none()
    if term is not None and item.heard_syllables:
        existing_learned = list(term.learned_readings or [])
        if item.heard_syllables not in existing_learned:
            term.learned_readings = [*existing_learned, item.heard_syllables]

    await log_hopro_event(
        db,
        "admin.learned_reading_approved",
        actor_user_id=admin.id,
        target_type="pending_learned_reading",
        target_id=item.id,
        commit=True,
    )
    return {"id": str(item.id), "status": item.status}


@router.post("/terms/pending/{pending_id}/reject/", dependencies=[Depends(verify_csrf)])
async def reject_pending_learned_reading(
    pending_id: uuid.UUID,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Reject a custom learned reading suggestion."""
    item = (
        await db.execute(
            select(PendingLearnedReading).where(PendingLearnedReading.id == pending_id)
        )
    ).scalar_one_or_none()
    if item is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Pending learned reading not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    item.status = LearnedReadingStatus.REJECTED.value
    item.reviewed_by_id = admin.id
    item.reviewed_at = datetime.now(UTC)
    await log_hopro_event(
        db,
        "admin.learned_reading_rejected",
        actor_user_id=admin.id,
        target_type="pending_learned_reading",
        target_id=item.id,
        commit=True,
    )
    return {"id": str(item.id), "status": item.status}


@router.get("/units/")
async def list_units(
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List Vietnamese spoken measurement unit mappings."""
    rows = (
        await db.execute(select(MeasurementUnit).order_by(MeasurementUnit.symbol))
    ).scalars().all()
    return {"count": len(rows), "results": [_serialize_unit(u) for u in rows]}


@router.post("/units/", status_code=status.HTTP_201_CREATED, dependencies=[Depends(verify_csrf)])
async def create_unit(
    payload: UnitIn,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Create a measurement unit mapping."""
    unit = MeasurementUnit(
        symbol=payload.symbol.strip(),
        spoken_forms=[s.strip() for s in payload.spoken_forms if s.strip()],
        is_active=payload.is_active,
    )
    db.add(unit)
    await db.flush()
    await log_hopro_event(
        db,
        "admin.unit_created",
        actor_user_id=admin.id,
        target_type="measurement_unit",
        target_id=unit.id,
        commit=True,
    )
    return _serialize_unit(unit)


@router.patch("/units/{unit_id}/", dependencies=[Depends(verify_csrf)])
async def update_unit(
    unit_id: uuid.UUID,
    payload: UnitPatchIn,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Update a measurement unit mapping."""
    unit = (
        await db.execute(select(MeasurementUnit).where(MeasurementUnit.id == unit_id))
    ).scalar_one_or_none()
    if unit is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Measurement unit not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if payload.symbol is not None:
        unit.symbol = payload.symbol.strip()
    if payload.spoken_forms is not None:
        unit.spoken_forms = [s.strip() for s in payload.spoken_forms if s.strip()]
    if payload.is_active is not None:
        unit.is_active = payload.is_active
    await log_hopro_event(
        db,
        "admin.unit_updated",
        actor_user_id=admin.id,
        target_type="measurement_unit",
        target_id=unit.id,
        commit=True,
    )
    return _serialize_unit(unit)


@router.delete("/units/{unit_id}/", dependencies=[Depends(verify_csrf)])
async def delete_unit(
    unit_id: uuid.UUID,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Delete a measurement unit mapping."""
    unit = (
        await db.execute(select(MeasurementUnit).where(MeasurementUnit.id == unit_id))
    ).scalar_one_or_none()
    if unit is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Measurement unit not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    await db.delete(unit)
    await log_hopro_event(
        db,
        "admin.unit_deleted",
        actor_user_id=admin.id,
        target_type="measurement_unit",
        target_id=unit_id,
        commit=True,
    )
    return {"status": "deleted"}


@router.get("/templates/")
async def list_templates(
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List uploaded minutes DOCX templates."""
    rows = (
        await db.execute(select(MinutesTemplate).order_by(MinutesTemplate.created_at.desc()))
    ).scalars().all()
    return {"count": len(rows), "results": [_serialize_template(t) for t in rows]}


@router.post(
    "/templates/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def upload_template(
    file: UploadFile = File(...),
    name: str = Query(default=""),
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Validate placeholders and upload a DOCX minutes template to object storage."""
    raw = await file.read()
    valid, report = validate_docx_template(raw)
    tpl_id = uuid.uuid4()
    tpl_name = name.strip() or (file.filename or "minutes-template.docx")
    file_key = f"hopro/templates/{tpl_id}.docx"

    try:
        s3 = S3StorageService(settings)
        client = s3.build_client(override_domain=False)
        client.put_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME,
            Key=file_key,
            Body=raw,
            ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    except ClientError:
        pass

    tpl = MinutesTemplate(
        id=tpl_id,
        name=tpl_name,
        file_key=file_key,
        placeholders_valid=valid,
        validation_report=report,
        is_active=False,
        uploaded_by_id=admin.id,
    )
    db.add(tpl)
    await db.flush()
    await log_hopro_event(
        db,
        "admin.template_uploaded",
        actor_user_id=admin.id,
        target_type="minutes_template",
        target_id=tpl.id,
        commit=True,
        placeholders_valid=valid,
    )
    return _serialize_template(tpl)


@router.delete("/templates/{template_id}/", dependencies=[Depends(verify_csrf)])
async def delete_template(
    template_id: uuid.UUID,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Delete an inactive minutes template."""
    tpl = (
        await db.execute(select(MinutesTemplate).where(MinutesTemplate.id == template_id))
    ).scalar_one_or_none()
    if tpl is None:
        raise HoproAPIException(
            code="NOT_FOUND", message="Template not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if tpl.is_active:
        raise HoproAPIException(
            code="CANNOT_DELETE_ACTIVE_TEMPLATE",
            message="Cannot delete the currently active minutes template.",
            status_code=status.HTTP_409_CONFLICT,
        )
    await db.delete(tpl)
    await log_hopro_event(
        db,
        "admin.template_deleted",
        actor_user_id=admin.id,
        target_type="minutes_template",
        target_id=template_id,
        commit=True,
    )
    return {"status": "deleted"}


@router.post("/templates/{template_id}/activate/", dependencies=[Depends(verify_csrf)])
async def activate_template(
    template_id: uuid.UUID,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Set a placeholder-valid DOCX template as the sole active template."""
    tpl = (
        await db.execute(select(MinutesTemplate).where(MinutesTemplate.id == template_id))
    ).scalar_one_or_none()
    if tpl is None:
        raise HoproAPIException(
            code="NOT_FOUND", message="Template not found.", status_code=status.HTTP_404_NOT_FOUND
        )
    if not tpl.placeholders_valid:
        raise HoproAPIException(
            code="INVALID_TEMPLATE_PLACEHOLDERS",
            message="Template is missing required placeholders and cannot be activated.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"validation_report": dict(tpl.validation_report or {})},
        )
    await db.execute(update(MinutesTemplate).values(is_active=False))
    tpl.is_active = True
    await log_hopro_event(
        db,
        "admin.template_activated",
        actor_user_id=admin.id,
        target_type="minutes_template",
        target_id=tpl.id,
        commit=True,
    )
    return _serialize_template(tpl)


@router.get("/settings/retention/")
async def get_retention_policy(
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Fetch global HopRo audio retention policy singleton."""
    policy = (
        await db.execute(select(RetentionPolicy).where(RetentionPolicy.singleton_key == 1))
    ).scalar_one_or_none()
    if policy is None:
        policy = RetentionPolicy(
            singleton_key=1, default_retention_days=7, allow_secretary_override=False
        )
        db.add(policy)
        await db.commit()
    return {
        "default_retention_days": policy.default_retention_days,
        "allow_secretary_override": policy.allow_secretary_override,
        "updated_at": policy.updated_at.isoformat(),
    }


@router.patch("/settings/retention/", dependencies=[Depends(verify_csrf)])
async def update_retention_policy(
    payload: RetentionPatchIn,
    admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Update global audio retention policy defaults (3, 7, or 14 days)."""
    if payload.default_retention_days not in (3, 7, 14):
        raise HoproAPIException(
            code="INVALID_RETENTION_DAYS",
            message="default_retention_days must be one of 3, 7, or 14.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    policy = (
        await db.execute(select(RetentionPolicy).where(RetentionPolicy.singleton_key == 1))
    ).scalar_one_or_none()
    if policy is None:
        policy = RetentionPolicy(singleton_key=1)
        db.add(policy)
    policy.default_retention_days = payload.default_retention_days
    if payload.allow_secretary_override is not None:
        policy.allow_secretary_override = payload.allow_secretary_override
    policy.updated_by_id = admin.id
    await log_hopro_event(
        db,
        "admin.retention_updated",
        actor_user_id=admin.id,
        target_type="retention_policy",
        commit=True,
        default_retention_days=policy.default_retention_days,
    )
    return {
        "default_retention_days": policy.default_retention_days,
        "allow_secretary_override": policy.allow_secretary_override,
        "updated_at": policy.updated_at.isoformat(),
    }


def _parse_iso_bound(value: str | None, param_name: str) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise HoproAPIException(
            code="INVALID_DATE",
            message=f"Query parameter '{param_name}' must be an ISO-8601 timestamp.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc


@router.get("/admin/audio-deletion-logs/")
async def list_audio_deletion_logs(
    from_ts: str | None = Query(default=None, alias="from"),
    to_ts: str | None = Query(default=None, alias="to"),
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List immutable audio retention deletion audit entries."""
    dt_from = _parse_iso_bound(from_ts, "from")
    dt_to = _parse_iso_bound(to_ts, "to")

    stmt = select(AudioDeletionAudit)
    if dt_from is not None:
        stmt = stmt.where(AudioDeletionAudit.executed_at >= dt_from)
    if dt_to is not None:
        stmt = stmt.where(AudioDeletionAudit.executed_at <= dt_to)
    rows = (
        await db.execute(stmt.order_by(AudioDeletionAudit.executed_at.desc()).limit(500))
    ).scalars().all()
    return {
        "count": len(rows),
        "results": [
            {
                "id": str(r.id),
                "meeting_id": str(r.meeting_id),
                "audio_id": str(r.audio_id),
                "file_key": r.file_key,
                "scheduled_delete_at": r.scheduled_delete_at.isoformat(),
                "executed_at": r.executed_at.isoformat(),
                "outcome": r.outcome,
                "error_code": r.error_code,
            }
            for r in rows
        ],
    }


@router.get("/admin/audit-logs/")
async def list_hopro_audit_logs(
    event_type: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Read-only content-free HopRo compliance audit log backed by `hopro_audit_logs`."""
    stmt = select(HoproAuditLog)
    if event_type:
        stmt = stmt.where(HoproAuditLog.event_type == event_type)
    rows = (
        await db.execute(
            stmt.order_by(HoproAuditLog.created_at.desc()).offset(offset).limit(limit)
        )
    ).scalars().all()
    return {
        "count": len(rows),
        "results": [
            {
                "id": str(r.id),
                "event_type": r.event_type,
                "actor_user_id": str(r.actor_user_id) if r.actor_user_id else None,
                "target_type": r.target_type,
                "target_id": str(r.target_id) if r.target_id else None,
                "metadata": r.metadata_json,
                "ip_hash": r.ip_hash,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }
