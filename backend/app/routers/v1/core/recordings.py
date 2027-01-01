"""Core `/recordings/` endpoints including Nginx `media-auth/` subrequest."""

import re
from datetime import timedelta
from urllib.parse import urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db, require_internal_token, verify_csrf
from app.core.exceptions import HoproAPIException
from app.models.core import (
    Recording,
    RecordingAccess,
    RecordingStatusChoices,
    RoleChoices,
    User,
)
from app.schemas.common import PaginatedResponse
from app.schemas.core import ExternalProcessEventIn, RecordingOut, RoomListOut
from app.services.s3 import S3StorageService

router = APIRouter(prefix="/recordings", tags=["core-recordings"])

_UUID_RE = r"[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}"


def _recording_key(recording: Recording, settings: Settings) -> str:
    return f"{settings.RECORDING_OUTPUT_FOLDER}/{recording.id}.{recording.extension}"


def _serialize_recording(recording: Recording, settings: Settings) -> RecordingOut:
    expired_at = (
        recording.created_at + timedelta(days=settings.RECORDING_EXPIRATION_DAYS)
        if settings.RECORDING_EXPIRATION_DAYS
        else None
    )
    return RecordingOut(
        id=recording.id,
        room=RoomListOut(
            id=recording.room.id,
            name=recording.room.name,
            slug=recording.room.slug,
            access_level=recording.room.access_level,
        ),
        created_at=recording.created_at,
        updated_at=recording.updated_at,
        status=recording.status,
        mode=recording.mode,
        options=recording.options or {},
        key=_recording_key(recording, settings),
        is_expired=False,
        expired_at=expired_at,
    )


@router.get("/", response_model=PaginatedResponse[RecordingOut])
async def list_recordings(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedResponse[RecordingOut]:
    """List recordings accessible to the current user."""
    base = (
        select(Recording)
        .join(RecordingAccess, RecordingAccess.recording_id == Recording.id)
        .where(RecordingAccess.user_id == user.id)
        .distinct()
    )
    total = int((await db.execute(select(func.count()).select_from(base.subquery()))).scalar_one())
    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            base.options(selectinload(Recording.room))
            .order_by(Recording.created_at.desc())
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()
    return PaginatedResponse(
        count=total,
        next=None,
        previous=None,
        results=[_serialize_recording(r, settings) for r in rows],
    )


@router.get("/media-auth/")
async def recording_media_auth(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Nginx `auth_request` endpoint returning SigV4 `X-Amz-*` headers for saved recordings."""
    original_url = request.headers.get(settings.MEDIA_AUTH_ORIGINAL_URL_HEADER)
    if not original_url:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Missing original URL header.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    pattern = re.compile(
        rf"{re.escape(settings.MEDIA_URL)}{re.escape(settings.RECORDING_OUTPUT_FOLDER)}/"
        rf"(?P<recording_id>{_UUID_RE})\.(?P<extension>mp4|ogg)$"
    )
    match = pattern.search(urlparse(original_url).path)
    if not match:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Unauthorized recording path.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    recording_id = UUID(match.group("recording_id"))
    extension = match.group("extension")
    stmt = (
        select(Recording)
        .options(selectinload(Recording.accesses), selectinload(Recording.room))
        .where(Recording.id == recording_id)
    )
    recording = (await db.execute(stmt)).scalar_one_or_none()
    if recording is None or recording.extension != extension:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Recording not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    has_access = any(acc.user_id == user.id for acc in recording.accesses)
    if not has_access or not recording.is_saved:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Access denied.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    headers = S3StorageService(settings).generate_media_auth_headers(
        _recording_key(recording, settings)
    )
    return Response(content="authorized", status_code=status.HTTP_200_OK, headers=headers)


@router.post("/external-process-hook/", dependencies=[Depends(require_internal_token)])
async def external_process_hook(
    payload: ExternalProcessEventIn,
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Receive external transcription/summary status callback for a recording."""
    stmt = select(Recording).where(Recording.external_process_id == payload.job_id)
    recording = (await db.execute(stmt)).scalar_one_or_none()
    if recording is None:
        return {"message": "Event processed."}

    if payload.type == "transcript":
        if payload.status == "success":
            recording.status = RecordingStatusChoices.EXTERNAL_PROCESS_SUCCESSFUL.value
            await db.commit()
        elif payload.status == "failure":
            recording.status = RecordingStatusChoices.EXTERNAL_PROCESS_FAILED.value
            await db.commit()
    return {"message": "Event processed."}


@router.get("/{recording_id}/", response_model=RecordingOut)
async def retrieve_recording(
    recording_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> RecordingOut:
    """Retrieve recording details for authorized user."""
    stmt = (
        select(Recording)
        .options(selectinload(Recording.room), selectinload(Recording.accesses))
        .where(Recording.id == recording_id)
    )
    recording = (await db.execute(stmt)).scalar_one_or_none()
    if recording is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Recording not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if not any(acc.user_id == user.id for acc in recording.accesses):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Access denied.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return _serialize_recording(recording, settings)


@router.delete(
    "/{recording_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def delete_recording(
    recording_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a finalized recording (recording owner/admin only)."""
    stmt = (
        select(Recording)
        .options(selectinload(Recording.accesses))
        .where(Recording.id == recording_id)
    )
    recording = (await db.execute(stmt)).scalar_one_or_none()
    if recording is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Recording not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    is_privileged = any(
        acc.user_id == user.id
        and acc.role in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value)
        for acc in recording.accesses
    )
    if not is_privileged or recording.status not in RecordingStatusChoices.final_statuses():
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You cannot delete this recording.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    await db.delete(recording)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
