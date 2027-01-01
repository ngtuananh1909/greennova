"""HopRo auth, preferences, avatar (S3 + data URL), Admin accounts & participant directory."""

import base64
import json
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from pydantic import BaseModel, EmailStr, Field
from redis.asyncio import Redis
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_db, get_redis, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import (
    get_hopro_user,
    get_or_create_profile,
    require_hopro_admin,
    require_meeting_creator,
)
from app.core.security import hash_password, verify_password
from app.core.sessions import (
    RedisSessionStore,
    clear_session_cookies,
    set_session_cookies,
)
from app.models.core import User
from app.models.hopro import AuthSource, FontScale, HoproRole, HoproUserProfile
from app.services.hopro_audit import log_hopro_event
from app.services.hopro_constants import LOCKOUT_DURATION_MINUTES, LOCKOUT_MAX_ATTEMPTS
from app.services.s3 import S3StorageService

router = APIRouter(tags=["hopro-auth"])

_DUMMY_PASSWORD_HASH: str | None = None
_ALLOWED_AVATAR_PREFIXES = (
    "data:image/png;base64,",
    "data:image/jpeg;base64,",
    "data:image/webp;base64,",
)
_MAX_AVATAR_CHARS = 1_500_000


def _lockout_key(employee_id: str) -> str:
    return f"hopro:lockout:{employee_id}"


def _run_dummy_check(password: str) -> None:
    global _DUMMY_PASSWORD_HASH  # noqa: PLW0603
    if _DUMMY_PASSWORD_HASH is None:
        _DUMMY_PASSWORD_HASH = hash_password("hopro-dummy-timing-guard")
    verify_password(password, _DUMMY_PASSWORD_HASH)


def _validate_password_strength(password: str) -> bool:
    return (
        len(password) >= 8
        and any(ch.islower() for ch in password)
        and any(ch.isdigit() for ch in password)
    )


def _generate_temp_password() -> str:
    digits = "".join(str(secrets.randbelow(10)) for _ in range(4))
    suffix = secrets.choice("abcdefghjkmnpqrstuvwxyz")
    return f"bsr{digits}{suffix}"


def _serialize_account(profile: HoproUserProfile, user: User, settings: Settings) -> dict[str, Any]:
    avatar_url = profile.avatar_data
    if profile.avatar_file_key:
        avatar_url = f"{settings.MEDIA_BASE_URL}{settings.MEDIA_URL}{profile.avatar_file_key}"
    return {
        "id": str(profile.id),
        "user_id": str(user.id),
        "employee_id": profile.employee_id,
        "full_name": user.full_name,
        "email": user.email,
        "department": profile.department,
        "role": profile.role,
        "font_scale": profile.font_scale,
        "avatar_url": avatar_url,
        "avatar_file_key": profile.avatar_file_key,
        "must_change_password": profile.must_change_password,
        "failed_login_count": profile.failed_login_count,
        "locked_until": profile.locked_until.isoformat() if profile.locked_until else None,
        "is_locked_by_admin": profile.is_locked_by_admin,
        "is_active": user.is_active,
        "auth_source": profile.auth_source,
        "created_at": profile.created_at.isoformat(),
    }


class EmployeeLoginIn(BaseModel):
    employee_id: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=1)


class PreferencesIn(BaseModel):
    font_scale: FontScale


class AdminCreateAccountIn(BaseModel):
    employee_id: str = Field(min_length=1, max_length=64)
    full_name: str = Field(min_length=1, max_length=100)
    department: str = Field(default="", max_length=128)
    role: HoproRole = HoproRole.PARTICIPANT
    email: EmailStr | None = None


class AdminUpdateAccountIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=100)
    department: str | None = Field(default=None, max_length=128)
    role: HoproRole | None = None
    is_locked_by_admin: bool | None = None
    unlock: bool = False


async def _handle_failed_login(
    *,
    db: AsyncSession,
    redis: Redis,
    profile: HoproUserProfile,
    now: datetime,
    cache_key: str,
    client_ip: str | None,
) -> None:
    if profile.locked_until and profile.locked_until <= now:
        profile.failed_login_count = 0
        profile.locked_until = None
    profile.failed_login_count += 1
    ttl = LOCKOUT_DURATION_MINUTES * 60
    if profile.failed_login_count >= LOCKOUT_MAX_ATTEMPTS:
        locked_until = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
        profile.locked_until = locked_until
        await log_hopro_event(
            db,
            "auth.login.lockout",
            actor_user_id=profile.user_id,
            target_type="user",
            target_id=profile.user_id,
            ip_address=client_ip,
            commit=True,
            outcome="failure",
            attempts=profile.failed_login_count,
        )
        await redis.set(
            cache_key,
            json.dumps(
                {
                    "attempts": profile.failed_login_count,
                    "locked_until_ts": locked_until.timestamp(),
                }
            ),
            ex=ttl,
        )
        raise HoproAPIException(
            code="ACCOUNT_LOCKED",
            message="Too many failed login attempts. Account locked for 15 minutes.",
            status_code=status.HTTP_423_LOCKED,
            details={"locked_until": locked_until.isoformat(), "remaining_seconds": ttl},
        )

    await log_hopro_event(
        db,
        "auth.login.invalid_password",
        actor_user_id=profile.user_id,
        target_type="user",
        target_id=profile.user_id,
        ip_address=client_ip,
        commit=True,
        outcome="failure",
    )
    await redis.set(
        cache_key,
        json.dumps({"attempts": profile.failed_login_count, "locked_until_ts": 0}),
        ex=ttl,
    )
    raise HoproAPIException(
        code="INVALID_CREDENTIALS",
        message="Invalid employee ID or password.",
        status_code=status.HTTP_401_UNAUTHORIZED,
    )


@router.post("/auth/login/")
async def employee_login(
    payload: EmployeeLoginIn,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Authenticate using Employee ID + password (supports Django PBKDF2 & Argon2)."""
    employee_id = payload.employee_id.strip()
    password = payload.password
    now = datetime.now(UTC)
    cache_key = _lockout_key(employee_id)
    client_ip = request.client.host if request.client else None

    raw_lock = await redis.get(cache_key)
    cached_lock: dict[str, Any] | None = (
        json.loads(raw_lock.decode("utf-8") if isinstance(raw_lock, bytes) else raw_lock)
        if raw_lock
        else None
    )

    stmt = (
        select(HoproUserProfile)
        .options(selectinload(HoproUserProfile.user))
        .where(HoproUserProfile.employee_id == employee_id)
        .with_for_update()
    )
    profile = (await db.execute(stmt)).scalar_one_or_none()

    if profile is not None and profile.is_locked_by_admin:
        await log_hopro_event(
            db,
            "auth.login.blocked_admin_lock",
            actor_user_id=profile.user_id,
            target_type="user",
            target_id=profile.user_id,
            ip_address=client_ip,
            commit=True,
            outcome="failure",
        )
        raise HoproAPIException(
            code="ACCOUNT_LOCKED",
            message="Account is locked by an administrator.",
            status_code=status.HTTP_423_LOCKED,
            details={"reason": "admin_locked"},
        )

    locked_until: datetime | None = None
    if profile is not None and profile.locked_until and profile.locked_until > now:
        locked_until = profile.locked_until
    elif cached_lock and float(cached_lock.get("locked_until_ts", 0)) > now.timestamp():
        locked_until = datetime.fromtimestamp(float(cached_lock["locked_until_ts"]), tz=UTC)

    if locked_until is not None:
        remaining = max(1, int((locked_until - now).total_seconds()))
        raise HoproAPIException(
            code="ACCOUNT_LOCKED",
            message="Account is temporarily locked due to too many failed attempts.",
            status_code=status.HTTP_423_LOCKED,
            details={"locked_until": locked_until.isoformat(), "remaining_seconds": remaining},
        )

    if profile is None or not profile.user.is_active:
        _run_dummy_check(password)
        await log_hopro_event(
            db,
            "auth.login.invalid",
            target_type="auth",
            ip_address=client_ip,
            commit=True,
            outcome="failure",
        )
        raise HoproAPIException(
            code="INVALID_CREDENTIALS",
            message="Invalid employee ID or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    pw_result = verify_password(password, profile.user.password)
    if not pw_result.valid:
        await _handle_failed_login(
            db=db,
            redis=redis,
            profile=profile,
            now=now,
            cache_key=cache_key,
            client_ip=client_ip,
        )

    # Transparent PBKDF2 -> Argon2 upgrade on login
    if pw_result.needs_rehash:
        profile.user.password = hash_password(password)
    profile.user.last_login = now
    profile.failed_login_count = 0
    profile.locked_until = None
    if profile.auth_source != AuthSource.EMPLOYEE_ID.value:
        profile.auth_source = AuthSource.EMPLOYEE_ID.value

    await log_hopro_event(
        db,
        "auth.login.success",
        actor_user_id=profile.user_id,
        target_type="user",
        target_id=profile.user_id,
        ip_address=client_ip,
        commit=True,
        role=profile.role,
        rehashed=pw_result.needs_rehash,
    )
    await redis.delete(cache_key)

    store = RedisSessionStore(redis, settings)
    session = await store.create_session(
        user_id=str(profile.user_id),
        auth_source=AuthSource.EMPLOYEE_ID.value,
    )
    set_session_cookies(response, session, settings)

    return {
        "user": _serialize_account(profile, profile.user, settings),
        "role": profile.role,
        "must_change_password": profile.must_change_password,
        "font_scale": profile.font_scale,
    }


@router.post("/auth/change-password/", dependencies=[Depends(verify_csrf)])
async def change_password(
    payload: ChangePasswordIn,
    request: Request,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, bool]:
    """Change current user password and clear `must_change_password` gate."""
    if not verify_password(payload.current_password, user.password).valid:
        raise HoproAPIException(
            code="INVALID_CREDENTIALS",
            message="Current password is incorrect.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if not _validate_password_strength(payload.new_password):
        raise HoproAPIException(
            code="WEAK_PASSWORD",
            message=(
                "New password must be at least 8 characters and include lowercase letters "
                "and a digit."
            ),
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user.password = hash_password(payload.new_password)
    profile = await get_or_create_profile(db, user)
    profile.must_change_password = False
    await log_hopro_event(
        db,
        "auth.password.changed",
        actor_user_id=user.id,
        target_type="user",
        target_id=user.id,
        ip_address=request.client.host if request.client else None,
        commit=True,
    )
    return {"must_change_password": False}


@router.post(
    "/auth/logout/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def hopro_logout(
    request: Request,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Terminate active Redis session."""
    session_id = request.cookies.get(settings.SESSION_COOKIE_NAME)
    await RedisSessionStore(redis, settings).delete_session(session_id)
    await log_hopro_event(
        db,
        "auth.logout",
        actor_user_id=user.id,
        target_type="user",
        target_id=user.id,
        commit=True,
    )
    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_session_cookies(resp, settings)
    return resp


@router.get("/auth/me/")
async def hopro_me(
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Return authenticated user's HopRo profile."""
    profile = await get_or_create_profile(db, user)
    return _serialize_account(profile, user, settings)


@router.patch("/me/preferences/", dependencies=[Depends(verify_csrf)])
async def update_preferences(
    payload: PreferencesIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Update accessibility font scale."""
    profile = await get_or_create_profile(db, user)
    profile.font_scale = payload.font_scale.value
    await log_hopro_event(
        db,
        "user.preferences.updated",
        actor_user_id=user.id,
        target_type="user",
        target_id=user.id,
        commit=True,
        font_scale=profile.font_scale,
    )
    return {"font_scale": profile.font_scale}


@router.patch("/me/avatar/", dependencies=[Depends(verify_csrf)])
async def update_avatar(
    request: Request,
    file: UploadFile | None = File(default=None),
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Persist user avatar in Garage S3 (`avatar_file_key`) or validated data URL."""
    profile = await get_or_create_profile(db, user)

    if file is not None:
        raw_bytes = await file.read()
        if not raw_bytes or len(raw_bytes) > 2 * 1024 * 1024:
            raise HoproAPIException(
                code="IMAGE_TOO_LARGE",
                message="Avatar image must be between 1 byte and 2 MB.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        content_type = file.content_type or "image/png"
        ext = ".png" if "png" in content_type else (".webp" if "webp" in content_type else ".jpg")
        key = f"hopro/avatars/{user.id}/{uuid.uuid4().hex}{ext}"
        if settings.AWS_S3_ACCESS_KEY_ID:
            S3StorageService(settings).build_client(override_domain=False).put_object(
                Bucket=settings.AWS_STORAGE_BUCKET_NAME,
                Key=key,
                Body=raw_bytes,
                ContentType=content_type,
            )
        profile.avatar_file_key = key
        profile.avatar_data = ""
        await log_hopro_event(
            db, "user.avatar.updated", actor_user_id=user.id, target_id=user.id, commit=True
        )
        return {"avatar_url": f"{settings.MEDIA_BASE_URL}{settings.MEDIA_URL}{key}"}

    body = await request.json()
    avatar_data = str(body.get("avatar_url") or "").strip()
    if not avatar_data:
        raise HoproAPIException(
            code="VALIDATION_ERROR",
            message="Avatar image data is required.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if not avatar_data.startswith(_ALLOWED_AVATAR_PREFIXES):
        raise HoproAPIException(
            code="INVALID_IMAGE_FORMAT",
            message="Avatar must be a PNG, JPEG, or WebP data URL.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if len(avatar_data) > _MAX_AVATAR_CHARS:
        raise HoproAPIException(
            code="IMAGE_TOO_LARGE",
            message="Avatar image is too large (max ~1 MB after crop).",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    # Offload decoded image bytes to Garage S3 when configured, keeping avatar_file_key canonical
    header, b64_payload = avatar_data.split(",", 1)
    ext = ".png" if "png" in header else (".webp" if "webp" in header else ".jpg")
    mime = "image/png" if "png" in header else ("image/webp" if "webp" in header else "image/jpeg")
    if settings.AWS_S3_ACCESS_KEY_ID:
        raw_bytes = base64.b64decode(b64_payload)
        key = f"hopro/avatars/{user.id}/{uuid.uuid4().hex}{ext}"
        S3StorageService(settings).build_client(override_domain=False).put_object(
            Bucket=settings.AWS_STORAGE_BUCKET_NAME,
            Key=key,
            Body=raw_bytes,
            ContentType=mime,
        )
        profile.avatar_file_key = key
        profile.avatar_data = ""
        url = f"{settings.MEDIA_BASE_URL}{settings.MEDIA_URL}{key}"
    else:
        profile.avatar_data = avatar_data
        profile.avatar_file_key = ""
        url = avatar_data

    await log_hopro_event(
        db, "user.avatar.updated", actor_user_id=user.id, target_id=user.id, commit=True
    )
    return {"avatar_url": url}


@router.delete("/me/avatar/", dependencies=[Depends(verify_csrf)])
async def delete_avatar(
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Remove user avatar."""
    profile = await get_or_create_profile(db, user)
    profile.avatar_data = ""
    profile.avatar_file_key = ""
    await log_hopro_event(
        db, "user.avatar.removed", actor_user_id=user.id, target_id=user.id, commit=True
    )
    return {"avatar_url": ""}


@router.get("/admin/accounts/")
async def list_admin_accounts(
    q: str = Query(default=""),
    role: str = Query(default=""),
    _admin: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Admin-only list of Employee ID accounts."""
    stmt = (
        select(HoproUserProfile)
        .join(User, HoproUserProfile.user_id == User.id)
        .options(selectinload(HoproUserProfile.user))
    )
    if q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                HoproUserProfile.employee_id.ilike(pat),
                User.full_name.ilike(pat),
                HoproUserProfile.department.ilike(pat),
                User.email.ilike(pat),
            )
        )
    if role.strip():
        stmt = stmt.where(HoproUserProfile.role == role.strip())

    rows = (
        (await db.execute(stmt.order_by(HoproUserProfile.created_at.desc())))
        .scalars()
        .all()
    )
    results = [_serialize_account(p, p.user, settings) for p in rows]
    return {"results": results, "count": len(results)}


@router.post(
    "/admin/accounts/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_admin_account(
    payload: AdminCreateAccountIn,
    admin_user: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Admin-only creation of Employee ID account with temporary password."""
    employee_id = payload.employee_id.strip()
    existing = (
        await db.execute(
            select(HoproUserProfile.id).where(HoproUserProfile.employee_id == employee_id)
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise HoproAPIException(
            code="DUPLICATE_EMPLOYEE_ID",
            message="An account with this employee ID already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    temp_password = _generate_temp_password()
    full_name = payload.full_name.strip()
    user = User(
        sub=f"hopro-{uuid.uuid4().hex[:16]}",
        email=str(payload.email) if payload.email else None,
        full_name=full_name,
        short_name=full_name.split()[-1] if full_name else "",
        password=hash_password(temp_password),
        is_active=True,
    )
    db.add(user)
    await db.flush()

    profile = HoproUserProfile(
        user_id=user.id,
        employee_id=employee_id,
        department=payload.department,
        role=payload.role.value,
        must_change_password=True,
        auth_source=AuthSource.EMPLOYEE_ID.value,
    )
    db.add(profile)
    await db.flush()
    await log_hopro_event(
        db,
        "admin.account.created",
        actor_user_id=admin_user.id,
        target_type="hopro_profile",
        target_id=profile.id,
        commit=True,
        role=profile.role,
    )
    await db.refresh(profile)
    out = _serialize_account(profile, user, settings)
    out["temp_password"] = temp_password
    return out


@router.patch("/admin/accounts/{account_id}/", dependencies=[Depends(verify_csrf)])
async def update_admin_account(
    account_id: uuid.UUID,
    payload: AdminUpdateAccountIn,
    admin_user: User = Depends(require_hopro_admin),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Admin-only update, role assignment, and lock/unlock."""
    stmt = (
        select(HoproUserProfile)
        .options(selectinload(HoproUserProfile.user))
        .where(HoproUserProfile.id == account_id)
    )
    profile = (await db.execute(stmt)).scalar_one_or_none()
    if profile is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Account not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if payload.full_name is not None:
        profile.user.full_name = payload.full_name.strip()
    if payload.department is not None:
        profile.department = payload.department
    if payload.role is not None:
        profile.role = payload.role.value

    unlock_requested = payload.unlock or (payload.is_locked_by_admin is False)
    if payload.is_locked_by_admin is not None:
        profile.is_locked_by_admin = payload.is_locked_by_admin
    if unlock_requested:
        profile.is_locked_by_admin = False
        profile.failed_login_count = 0
        profile.locked_until = None
        if profile.employee_id:
            await redis.delete(_lockout_key(profile.employee_id))

    await log_hopro_event(
        db,
        "admin.account.updated",
        actor_user_id=admin_user.id,
        target_type="hopro_profile",
        target_id=profile.id,
        commit=True,
        role=profile.role,
        locked=profile.is_locked_by_admin,
    )
    return _serialize_account(profile, profile.user, settings)


@router.get("/participants-directory/")
async def participants_directory(
    q: str = Query(default=""),
    _creator: User = Depends(require_meeting_creator),
    db: AsyncSession = Depends(get_db),
) -> dict[str, list[dict[str, Any]]]:
    """Directory lookup for Secretary/Chair when assigning meeting participants."""
    stmt = (
        select(HoproUserProfile)
        .join(User, HoproUserProfile.user_id == User.id)
        .options(selectinload(HoproUserProfile.user))
        .where(HoproUserProfile.role != HoproRole.ADMIN.value)
    )
    if q.strip():
        pat = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                HoproUserProfile.employee_id.ilike(pat),
                User.full_name.ilike(pat),
                HoproUserProfile.department.ilike(pat),
            )
        )
    rows = (await db.execute(stmt.limit(50))).scalars().all()
    results = [
        {
            "id": str(p.user_id),
            "employee_id": p.employee_id,
            "full_name": p.user.full_name or p.employee_id or str(p.user_id),
            "department": p.department,
            "role": p.role,
        }
        for p in rows
    ]
    return {"results": results}
