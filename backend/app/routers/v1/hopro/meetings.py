"""HopRo meeting CRUD, document upload & term extraction, and per-meeting terminology."""

import secrets
import string
import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_db, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import (
    check_meeting_content_access,
    get_hopro_user,
    get_or_create_profile,
    require_meeting_creator,
    resolve_meeting_by_ref,
)
from app.models.core import Resource, ResourceAccess, RoleChoices, Room, RoomAccessLevel, User
from app.models.hopro import (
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
from app.services.hopro_audit import log_hopro_event
from app.services.hopro_domain import (
    extract_terms_from_text,
    extract_text_from_document,
    validate_meeting_document,
)
from app.services.s3 import S3StorageService

router = APIRouter(tags=["hopro-meetings"])


async def _generate_short_room_slug(db: AsyncSession) -> str:
    chars = string.ascii_lowercase
    for _ in range(20):
        p1 = "".join(secrets.choice(chars) for _ in range(3))
        p2 = "".join(secrets.choice(chars) for _ in range(4))
        p3 = "".join(secrets.choice(chars) for _ in range(3))
        candidate = f"{p1}-{p2}-{p3}"
        exists = (
            await db.execute(select(Room.resource_id).where(Room.slug == candidate))
        ).scalar_one_or_none()
        if exists is None:
            return candidate
    raise RuntimeError("Could not generate a unique room slug after 20 attempts.")


async def _serialize_meeting(
    db: AsyncSession,
    meeting: HoproMeeting,
    *,
    include_details: bool = False,
) -> dict[str, Any]:
    user_ids = {meeting.chair_id, meeting.secretary_id}
    if include_details:
        user_ids.update(p.user_id for p in meeting.participants)
    users = {
        u.id: u
        for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all()
    }
    chair = users.get(meeting.chair_id)
    secretary = users.get(meeting.secretary_id)
    data: dict[str, Any] = {
        "id": str(meeting.id),
        "room_id": str(meeting.room_id),
        "room_slug": meeting.room.slug if meeting.room else None,
        "title": meeting.title,
        "mode": meeting.mode,
        "scheduled_at": meeting.scheduled_at.isoformat(),
        "status": meeting.status,
        "chair_id": str(meeting.chair_id),
        "chair_name": (chair.full_name or str(chair.id)) if chair else "",
        "secretary_id": str(meeting.secretary_id),
        "secretary_name": (secretary.full_name or str(secretary.id)) if secretary else "",
        "retention_days": meeting.retention_days,
        "audio_delete_at": meeting.audio_delete_at.isoformat() if meeting.audio_delete_at else None,
        "is_encrypted": meeting.room.is_encrypted if meeting.room else False,
        "created_at": meeting.created_at.isoformat(),
    }
    if include_details:
        data["participants"] = [
            {
                "user_id": str(p.user_id),
                "full_name": (
                    (users[p.user_id].full_name or str(p.user_id))
                    if p.user_id in users
                    else str(p.user_id)
                ),
                "meeting_role": p.meeting_role,
                "has_consented": p.has_consented,
                "consented_at": p.consented_at.isoformat() if p.consented_at else None,
                "is_remote_playback_device": p.is_remote_playback_device,
            }
            for p in meeting.participants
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
            for d in meeting.documents
        ]
        data["terms"] = [
            {
                "id": str(t.id),
                "canonical_text": t.canonical_text,
                "category": t.category,
                "readings": t.readings,
                "source": t.source,
            }
            for t in meeting.term_overrides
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
            for c in meeting.conclusions
        ]
        data["minutes_id"] = str(meeting.minutes.id) if meeting.minutes else None
    return data


class MeetingCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    mode: MeetingMode = MeetingMode.IN_ROOM
    scheduled_at: datetime
    chair_id: uuid.UUID | None = None
    secretary_id: uuid.UUID | None = None
    participant_ids: list[uuid.UUID] = Field(default_factory=list)
    retention_days: int | None = None


class MeetingPatchIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    mode: MeetingMode | None = None
    scheduled_at: datetime | None = None


class MeetingTermsUpdateIn(BaseModel):
    terms: list[dict[str, Any]]


@router.get("/meetings/")
async def list_meetings(
    status_filter: str = Query(default="", alias="status"),
    q: str = Query(default=""),
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """List meetings where user is chair, secretary, or explicit participant."""
    profile = await get_or_create_profile(db, user)
    stmt = (
        select(HoproMeeting)
        .options(selectinload(HoproMeeting.room))
        .outerjoin(MeetingParticipant, MeetingParticipant.meeting_id == HoproMeeting.id)
        .where(
            or_(
                HoproMeeting.chair_id == user.id,
                HoproMeeting.secretary_id == user.id,
                MeetingParticipant.user_id == user.id,
            )
        )
        .distinct()
    )
    if status_filter.strip():
        stmt = stmt.where(HoproMeeting.status == status_filter.strip())
    if q.strip():
        stmt = stmt.where(HoproMeeting.title.ilike(f"%{q.strip()}%"))

    meetings = (await db.execute(stmt.order_by(HoproMeeting.scheduled_at.desc()))).scalars().all()
    if profile.role == HoproRole.ADMIN.value and not meetings:
        raise HoproAPIException(
            code="ADMIN_CONTENT_ISOLATION",
            message="Admin accounts do not have automatic access to meeting lists.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    results = [await _serialize_meeting(db, m) for m in meetings]
    return {"results": results, "count": len(results)}


@router.post(
    "/meetings/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_meeting(
    payload: MeetingCreateIn,
    creator: User = Depends(require_meeting_creator),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Create a HopRo meeting linked 1:1 to a restricted `meet_room`."""
    if payload.retention_days is not None:
        if payload.retention_days not in (3, 7, 14):
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="retention_days must be 3, 7, or 14.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        policy = (await db.execute(select(RetentionPolicy).limit(1))).scalar_one_or_none()
        default_days = policy.default_retention_days if policy else 7
        allow_override = policy.allow_secretary_override if policy else False
        if payload.retention_days != default_days and not allow_override:
            raise HoproAPIException(
                code="RETENTION_OVERRIDE_DISABLED",
                message="Admin policy disables per-meeting retention override.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    chair_id = payload.chair_id or creator.id
    secretary_id = payload.secretary_id or creator.id
    chair = (await db.execute(select(User).where(User.id == chair_id))).scalar_one_or_none()
    secretary = (await db.execute(select(User).where(User.id == secretary_id))).scalar_one_or_none()
    if chair is None or secretary is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Chair or Secretary user not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    extra_users = list(
        (await db.execute(select(User).where(User.id.in_(payload.participant_ids))))
        .scalars()
        .all()
    )
    unique_slug = await _generate_short_room_slug(db)

    resource = Resource()
    db.add(resource)
    await db.flush()

    room = Room(
        resource_id=resource.id,
        name=unique_slug,
        slug=unique_slug,
        access_level=RoomAccessLevel.RESTRICTED.value,
    )
    db.add(room)
    db.add(
        ResourceAccess(resource_id=resource.id, user_id=creator.id, role=RoleChoices.OWNER.value)
    )

    seen_access = {creator.id}
    for adm in (chair, secretary):
        if adm.id not in seen_access:
            db.add(
                ResourceAccess(
                    resource_id=resource.id, user_id=adm.id, role=RoleChoices.ADMIN.value
                )
            )
            seen_access.add(adm.id)
    for part in extra_users:
        if part.id not in seen_access:
            db.add(
                ResourceAccess(
                    resource_id=resource.id, user_id=part.id, role=RoleChoices.MEMBER.value
                )
            )
            seen_access.add(part.id)

    meeting = HoproMeeting(
        room_id=resource.id,
        title=payload.title.strip(),
        mode=payload.mode.value,
        scheduled_at=payload.scheduled_at,
        chair_id=chair.id,
        secretary_id=secretary.id,
        retention_days=payload.retention_days,
        created_by_id=creator.id,
    )
    db.add(meeting)
    await db.flush()

    role_map: dict[uuid.UUID, str] = {u.id: HoproRole.PARTICIPANT.value for u in extra_users}
    role_map.setdefault(creator.id, HoproRole.PARTICIPANT.value)
    role_map[secretary.id] = HoproRole.SECRETARY.value
    role_map[chair.id] = HoproRole.CHAIR.value
    for uid, m_role in role_map.items():
        db.add(MeetingParticipant(meeting_id=meeting.id, user_id=uid, meeting_role=m_role))

    await log_hopro_event(
        db,
        "meeting.created",
        actor_user_id=creator.id,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
        mode=meeting.mode,
    )
    loaded = await resolve_meeting_by_ref(db, str(meeting.id), with_details=True)
    return await _serialize_meeting(db, loaded, include_details=True)


@router.get("/meetings/{meeting_id}/")
async def retrieve_meeting(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    meeting = await resolve_meeting_by_ref(db, meeting_id, with_details=True)
    await check_meeting_content_access(db, user, meeting)
    return await _serialize_meeting(db, meeting, include_details=True)


@router.patch("/meetings/{meeting_id}/", dependencies=[Depends(verify_csrf)])
async def update_meeting(
    meeting_id: str,
    payload: MeetingPatchIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    meeting = await resolve_meeting_by_ref(db, meeting_id, with_details=True)
    await check_meeting_content_access(db, user, meeting)
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only assigned Secretary or Chair may modify this meeting.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if payload.title is not None and payload.title.strip():
        meeting.title = payload.title.strip()
    if payload.mode is not None:
        meeting.mode = payload.mode.value
    if payload.scheduled_at is not None:
        meeting.scheduled_at = payload.scheduled_at
    await db.commit()
    loaded = await resolve_meeting_by_ref(db, str(meeting.id), with_details=True)
    return await _serialize_meeting(db, loaded, include_details=True)


@router.delete("/meetings/{meeting_id}/", dependencies=[Depends(verify_csrf)])
async def cancel_meeting(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only assigned Secretary or Chair may modify this meeting.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if meeting.status in (MeetingStatus.LIVE.value, MeetingStatus.SIGNED.value):
        raise HoproAPIException(
            code="INVALID_MEETING_STATE",
            message="Cannot cancel an active or signed meeting.",
            status_code=status.HTTP_409_CONFLICT,
        )
    meeting.status = MeetingStatus.CANCELLED.value
    await log_hopro_event(
        db,
        "meeting.cancelled",
        actor_user_id=user.id,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
    )
    return {"id": str(meeting.id), "status": meeting.status}


@router.post(
    "/meetings/{meeting_id}/documents/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def upload_meeting_document(
    meeting_id: str,
    file: UploadFile | None = File(default=None),
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Upload <=20MB .docx/.xlsx/.pdf document and extract meeting terms."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only assigned Secretary or Chair can upload meeting documents.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if file is None:
        raise HoproAPIException(
            code="INVALID_FILE_TYPE_OR_SIZE",
            message="Document file is required.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    raw_bytes = await file.read()
    ext, mime_type, raw_bytes = validate_meeting_document(
        file.filename or "", file.content_type, raw_bytes
    )
    doc_id = uuid.uuid4()
    file_key = f"hopro/documents/{meeting.id}/{doc_id}{ext}"
    if settings.AWS_S3_ACCESS_KEY_ID:
        try:
            S3StorageService(settings).build_client(override_domain=False).put_object(
                Bucket=settings.AWS_STORAGE_BUCKET_NAME,
                Key=file_key,
                Body=raw_bytes,
                ContentType=mime_type,
            )
        except Exception:  # noqa: S110
            pass

    extracted_text = extract_text_from_document(ext, raw_bytes)
    global_terms = list(
        (
            await db.execute(
                select(TerminologyEntry).where(TerminologyEntry.deleted_at.is_(None))
            )
        )
        .scalars()
        .all()
    )
    extracted_terms = extract_terms_from_text(extracted_text, global_terms)

    doc = MeetingDocument(
        id=doc_id,
        meeting_id=meeting.id,
        file_key=file_key,
        original_name=(file.filename or "document")[:255],
        mime_type=mime_type[:128],
        size_bytes=len(raw_bytes),
        extracted_terms=extracted_terms,
        extracted_text=extracted_text[:50000],
        uploaded_by_id=user.id,
    )
    db.add(doc)

    existing_overrides = {
        o.canonical_text.lower()
        for o in (
            await db.execute(
                select(MeetingTermOverride).where(MeetingTermOverride.meeting_id == meeting.id)
            )
        )
        .scalars()
        .all()
    }
    for item in extracted_terms:
        key = item["canonical_text"].lower()
        if key not in existing_overrides:
            db.add(
                MeetingTermOverride(
                    meeting_id=meeting.id,
                    canonical_text=item["canonical_text"],
                    category=item.get("category", TermCategory.LETTER_ACRONYM.value),
                    readings=item.get("readings", []),
                    source=item.get("source", "extracted"),
                )
            )
            existing_overrides.add(key)

    await log_hopro_event(
        db,
        "meeting.document.uploaded",
        actor_user_id=user.id,
        target_type="document",
        target_id=doc.id,
        commit=True,
        size_bytes=len(raw_bytes),
    )
    return {
        "id": str(doc.id),
        "original_name": doc.original_name,
        "size_bytes": doc.size_bytes,
        "extracted_terms": extracted_terms,
    }


@router.get("/meetings/{meeting_id}/terms/")
async def get_meeting_terms(
    meeting_id: str,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    meeting = await resolve_meeting_by_ref(db, meeting_id, with_details=True)
    await check_meeting_content_access(db, user, meeting)
    overrides = [
        {
            "id": str(t.id),
            "canonical_text": t.canonical_text,
            "category": t.category,
            "readings": t.readings,
            "source": t.source,
        }
        for t in meeting.term_overrides
    ]
    global_entries = (
        (
            await db.execute(
                select(TerminologyEntry).where(TerminologyEntry.deleted_at.is_(None))
            )
        )
        .scalars()
        .all()
    )
    global_terms = [
        {
            "id": str(g.id),
            "canonical_text": g.canonical_text,
            "category": g.category,
            "readings": list(
                dict.fromkeys(
                    list(g.vi_readings or [])
                    + list(g.en_readings or [])
                    + list(g.learned_readings or [])
                )
            ),
            "source": "global",
        }
        for g in global_entries
    ]
    return {"terms": overrides, "global_terms": global_terms}


@router.post("/meetings/{meeting_id}/terms/", dependencies=[Depends(verify_csrf)])
async def update_meeting_terms(
    meeting_id: str,
    payload: MeetingTermsUpdateIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)
    if user.id not in (meeting.secretary_id, meeting.chair_id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only assigned Secretary or Chair can edit meeting terms.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    await db.execute(
        delete(MeetingTermOverride).where(MeetingTermOverride.meeting_id == meeting.id)
    )
    valid_cats = {c.value for c in TermCategory}
    saved: list[MeetingTermOverride] = []
    seen: set[str] = set()
    for item in payload.terms:
        canonical = str(item.get("canonical_text") or "").strip()
        if not canonical or canonical.lower() in seen:
            continue
        seen.add(canonical.lower())
        cat = str(item.get("category") or TermCategory.LETTER_ACRONYM.value)
        if cat not in valid_cats:
            cat = TermCategory.LETTER_ACRONYM.value
        readings = [str(r).strip() for r in (item.get("readings") or []) if str(r).strip()]
        obj = MeetingTermOverride(
            meeting_id=meeting.id,
            canonical_text=canonical,
            category=cat,
            readings=readings,
            source=str(item.get("source") or "manual"),
        )
        db.add(obj)
        saved.append(obj)

    await db.commit()
    return {
        "count": len(saved),
        "terms": [
            {
                "id": str(o.id),
                "canonical_text": o.canonical_text,
                "category": o.category,
                "readings": o.readings,
                "source": o.source,
            }
            for o in saved
        ],
    }
