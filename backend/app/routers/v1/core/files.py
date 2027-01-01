"""Core `/files` endpoints (supporting both no-trailing-slash and trailing-slash) & media-auth."""

import re
from datetime import UTC, datetime
from os.path import splitext
from urllib.parse import unquote, urlparse
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db, verify_csrf
from app.core.exceptions import HoproAPIException
from app.models.core import File, FileUploadStateChoices, User
from app.schemas.common import PaginatedResponse
from app.schemas.core import FileCreateIn, FileOut, FileUpdateIn, UserLightOut
from app.services.s3 import S3StorageService, detect_file_mimetype

router = APIRouter(tags=["core-files"])

_UUID_RE = r"[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}"
_EXT_RE = r"[a-zA-Z0-9]{1,10}"


def _ensure_files_enabled(settings: Settings) -> None:
    if not settings.FILE_UPLOAD_ENABLED:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="File uploads are disabled.",
            status_code=status.HTTP_404_NOT_FOUND,
        )


def _serialize_file(
    file_obj: File,
    user: User,
    settings: Settings,
    *,
    include_policy: bool = False,
) -> FileOut:
    url = (
        f"{settings.MEDIA_BASE_URL}{settings.MEDIA_URL}"
        f"{file_obj.get_file_key(settings.FILE_UPLOAD_PATH)}"
        if file_obj.is_ready
        else None
    )
    policy = (
        S3StorageService(settings).generate_presigned_upload_url(
            file_obj.get_temporary_file_key(settings.FILE_UPLOAD_TMP_PATH)
        )
        if include_policy and not file_obj.is_ready
        else None
    )
    creator = UserLightOut.model_validate(file_obj.creator) if file_obj.creator else None
    return FileOut(
        id=file_obj.id,
        created_at=file_obj.created_at,
        updated_at=file_obj.updated_at,
        title=file_obj.title,
        type=file_obj.type,
        creator=creator,
        deleted_at=file_obj.deleted_at,
        hard_deleted_at=file_obj.hard_deleted_at,
        filename=file_obj.filename,
        upload_state=file_obj.upload_state,
        mimetype=file_obj.mimetype,
        size=file_obj.size,
        description=file_obj.description,
        url=url,
        abilities=file_obj.get_abilities(user.id),
        policy=policy,
    )


@router.get("/files", response_model=PaginatedResponse[FileOut])
@router.get("/files/", response_model=PaginatedResponse[FileOut])
async def list_files(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    is_creator_me: bool | None = Query(default=None),
    type: str | None = Query(default=None),
    upload_state: str | None = Query(default=None),
    is_deleted: bool | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedResponse[FileOut]:
    """List user's files; supports both `/files` (listFiles.ts:54) and `/files/`."""
    _ensure_files_enabled(settings)

    stmt = select(File).where(
        File.hard_deleted_at.is_(None),
        File.creator_id == user.id,
    )
    if is_creator_me is False:
        stmt = stmt.where(File.creator_id != user.id)
    if type is not None:
        stmt = stmt.where(File.type == type)
    if upload_state is not None:
        stmt = stmt.where(File.upload_state == upload_state)
    if is_deleted is True:
        stmt = stmt.where(File.deleted_at.is_not(None))
    elif is_deleted is False:
        stmt = stmt.where(File.deleted_at.is_(None))

    total = int((await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar_one())
    offset = (page - 1) * page_size
    rows = (
        await db.execute(stmt.order_by(File.updated_at.desc()).offset(offset).limit(page_size))
    ).scalars().all()

    results = [_serialize_file(row, user, settings) for row in rows]
    return PaginatedResponse(count=total, next=None, previous=None, results=results)


@router.post(
    "/files",
    response_model=FileOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
@router.post(
    "/files/",
    response_model=FileOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_file(
    payload: FileCreateIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileOut:
    """Register a new file in `pending` state and issue a presigned Garage S3 PUT URL."""
    _ensure_files_enabled(settings)

    if payload.id is not None:
        existing = (
            await db.execute(select(File.id).where(File.id == payload.id))
        ).scalar_one_or_none()
        if existing is not None:
            raise HoproAPIException(
                code="FILE_EXISTS",
                message="A file with this ID already exists.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    root, ext = splitext(payload.filename)
    if settings.FILE_UPLOAD_APPLY_RESTRICTIONS:
        cfg = settings.FILE_UPLOAD_RESTRICTIONS.get(payload.type, {})
        allowed_exts = cfg.get("allowed_extensions", [])
        if allowed_exts and ext.lower() not in allowed_exts:
            raise HoproAPIException(
                code="FILE_EXTENSION_NOT_ALLOWED",
                message="This file extension is not allowed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        max_count = cfg.get("max_count_by_user", 12)
        current_count = int(
            (
                await db.execute(
                    select(func.count(File.id)).where(
                        File.creator_id == user.id,
                        File.deleted_at.is_(None),
                        File.type == payload.type,
                    )
                )
            ).scalar_one()
        )
        if current_count >= max_count:
            raise HoproAPIException(
                code="MAX_FILES_REACHED",
                message="You have reached the maximum number of files for this type.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

    file_obj = File(
        id=payload.id or uuid4(),
        type=payload.type,
        title=payload.title or root or payload.filename,
        filename=payload.filename,
        description=payload.description,
        creator_id=user.id,
        upload_state=FileUploadStateChoices.PENDING.value,
    )
    db.add(file_obj)
    await db.commit()
    await db.refresh(file_obj)
    return _serialize_file(file_obj, user, settings, include_policy=True)


@router.get("/files/media-auth/")
async def files_media_auth(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Nginx `auth_request` endpoint authorizing file downloads with S3 SigV4 headers."""
    _ensure_files_enabled(settings)

    original_url = request.headers.get(settings.MEDIA_AUTH_ORIGINAL_URL_HEADER)
    if not original_url:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Missing original URL header.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    pattern = re.compile(
        rf"{re.escape(settings.MEDIA_URL)}"
        rf"(?P<key>{re.escape(settings.FILE_UPLOAD_PATH)}/(?P<pk>{_UUID_RE})\.{_EXT_RE})$"
    )
    match = pattern.search(unquote(urlparse(original_url).path))
    if not match:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Invalid media path.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    file_id = UUID(match.group("pk"))
    file_obj = (await db.execute(select(File).where(File.id == file_id))).scalar_one_or_none()
    if (
        file_obj is None
        or file_obj.deleted_at is not None
        or file_obj.creator_id != user.id
        or not file_obj.is_ready
    ):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Access denied.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    headers = S3StorageService(settings).generate_media_auth_headers(match.group("key"))
    return Response(content="authorized", status_code=status.HTTP_200_OK, headers=headers)


async def _load_owned_file(db: AsyncSession, file_id: UUID, user: User) -> File:
    file_obj = (await db.execute(select(File).where(File.id == file_id))).scalar_one_or_none()
    if (
        file_obj is None
        or file_obj.deleted_at is not None
        or file_obj.hard_deleted_at is not None
        or file_obj.creator_id != user.id
    ):
        raise HoproAPIException(
            code="NOT_FOUND",
            message="File not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return file_obj


@router.get("/files/{file_id}/", response_model=FileOut)
async def retrieve_file(
    file_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileOut:
    """Retrieve metadata for a user-owned file."""
    _ensure_files_enabled(settings)
    file_obj = await _load_owned_file(db, file_id, user)
    return _serialize_file(file_obj, user, settings)


@router.patch("/files/{file_id}/", response_model=FileOut, dependencies=[Depends(verify_csrf)])
@router.put("/files/{file_id}/", response_model=FileOut, dependencies=[Depends(verify_csrf)])
async def update_file(
    file_id: UUID,
    payload: FileUpdateIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileOut:
    """Update file title or description."""
    _ensure_files_enabled(settings)
    file_obj = await _load_owned_file(db, file_id, user)
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(file_obj, k, v)
    await db.commit()
    await db.refresh(file_obj)
    return _serialize_file(file_obj, user, settings)


@router.delete(
    "/files/{file_id}/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def delete_file(
    file_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Soft-delete a user-owned file."""
    _ensure_files_enabled(settings)
    file_obj = await _load_owned_file(db, file_id, user)
    file_obj.deleted_at = datetime.now(UTC)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/files/{file_id}/upload-ended/",
    response_model=FileOut,
    dependencies=[Depends(verify_csrf)],
)
async def upload_ended(
    file_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> FileOut:
    """Finalize direct-to-S3 file upload, inspect magic bytes & size, mark `ready`."""
    _ensure_files_enabled(settings)
    file_obj = await _load_owned_file(db, file_id, user)
    if file_obj.upload_state != FileUploadStateChoices.PENDING.value:
        raise HoproAPIException(
            code="FILE_NOT_PENDING",
            message="This action is only available for files in PENDING state.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    s3 = S3StorageService(settings)
    tmp_key = file_obj.get_temporary_file_key(settings.FILE_UPLOAD_TMP_PATH)
    final_key = file_obj.get_file_key(settings.FILE_UPLOAD_PATH)

    size_bytes, head_bytes = s3.finalize_uploaded_file(tmp_key, final_key)
    mimetype = detect_file_mimetype(head_bytes, file_obj.filename)

    if settings.FILE_UPLOAD_APPLY_RESTRICTIONS:
        cfg = settings.FILE_UPLOAD_RESTRICTIONS.get(file_obj.type, {})
        max_size = cfg.get("max_size")
        allowed_mimes = cfg.get("allowed_mimetypes", [])
        if max_size and size_bytes > max_size:
            file_obj.deleted_at = datetime.now(UTC)
            file_obj.hard_deleted_at = datetime.now(UTC)
            await db.commit()
            raise HoproAPIException(
                code="FILE_SIZE_EXCEEDED",
                message="The file size is higher than the allowed max size.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if allowed_mimes and mimetype not in allowed_mimes:
            file_obj.deleted_at = datetime.now(UTC)
            file_obj.hard_deleted_at = datetime.now(UTC)
            await db.commit()
            raise HoproAPIException(
                code="FILE_TYPE_NOT_ALLOWED",
                message="The file type is not allowed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    file_obj.upload_state = FileUploadStateChoices.READY.value
    file_obj.mimetype = mimetype
    file_obj.size = size_bytes
    await db.commit()
    await db.refresh(file_obj)
    return _serialize_file(file_obj, user, settings)
