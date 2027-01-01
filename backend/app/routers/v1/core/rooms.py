"""Core `/rooms/` endpoints: CRUD, join, lobby, LiveKit webhook, recording controls."""

import json
import re
import secrets
import string
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db, get_optional_user, get_redis, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.security import sign_participant_id, unsign_participant_id
from app.models.core import (
    EncryptionMode,
    Recording,
    RecordingAccess,
    RecordingStatusChoices,
    Resource,
    ResourceAccess,
    RoleChoices,
    Room,
    RoomAccessLevel,
    User,
)
from app.schemas.common import PaginatedResponse
from app.schemas.core import (
    CreationCallbackIn,
    JoinRoomIn,
    MuteParticipantIn,
    ParticipantEntryDecisionIn,
    ParticipantRoleIn,
    RaiseHandIn,
    RemoveParticipantIn,
    RenameParticipantIn,
    RequestEntryIn,
    ResourceAccessOut,
    RoomCreateIn,
    RoomInviteIn,
    RoomOut,
    RoomUpdateIn,
    StartRecordingIn,
    ToggleSubtitleIn,
    UpdateParticipantIn,
    UserOut,
)
from app.services.livekit import (
    LiveKitParticipantNotFoundError,
    LiveKitServiceError,
    LiveKitTrackNotFoundError,
    delete_livekit_room,
    extract_livekit_auth_token,
    generate_livekit_config,
    lower_all_livekit_hands,
    mute_livekit_participant_track,
    remove_livekit_participant,
    send_livekit_room_data,
    sync_livekit_room_metadata,
    toggle_livekit_hand,
    update_livekit_participant,
    verify_livekit_bearer_token,
    verify_livekit_webhook,
)
from app.services.lobby import AsyncLobbyService, can_bypass_lobby

router = APIRouter(prefix="/rooms", tags=["core-rooms"])


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    if not cleaned:
        return "".join(secrets.choice(string.ascii_lowercase) for _ in range(8))
    return cleaned[:100]


def _is_uuid(value: str) -> bool:
    try:
        UUID(value)
        return True
    except ValueError:
        return False


def _get_user_role(room: Room, user: User | None) -> str | None:
    if user is None or not room.resource or not room.resource.accesses:
        return None
    role: str | None = None
    for access in room.resource.accesses:
        if access.user_id != user.id:
            continue
        if access.role == RoleChoices.OWNER.value:
            return RoleChoices.OWNER.value
        if access.role == RoleChoices.ADMIN.value:
            role = RoleChoices.ADMIN.value
        elif access.role == RoleChoices.MEMBER.value and role != RoleChoices.ADMIN.value:
            role = RoleChoices.MEMBER.value
    return role


async def _load_room(
    db: AsyncSession, room_ref: str, *, for_update: bool = False
) -> Room | None:
    stmt = select(Room).options(
        selectinload(Room.resource)
        .selectinload(Resource.accesses)
        .selectinload(ResourceAccess.user)
    )
    if _is_uuid(room_ref):
        stmt = stmt.where(Room.resource_id == UUID(room_ref))
    else:
        stmt = stmt.where(Room.slug == _slugify(room_ref))
    if for_update:
        stmt = stmt.with_for_update(of=Room)
    return (await db.execute(stmt)).scalar_one_or_none()


async def _require_room(db: AsyncSession, room_ref: str, *, for_update: bool = False) -> Room:
    room = await _load_room(db, room_ref, for_update=for_update)
    if room is None or room.is_deleted:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Room not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return room


def _serialize_room(
    room: Room,
    user: User | None,
    settings: Settings,
    *,
    role: str | None = None,
    livekit: dict[str, Any] | None = None,
) -> dict[str, Any]:
    effective_role = role if role is not None else _get_user_role(room, user)
    is_admin_or_owner = effective_role in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value)
    data: dict[str, Any] = {
        "id": room.id,
        "name": room.name,
        "slug": room.slug,
        "configuration": room.configuration or {},
        "access_level": room.access_level,
        "encryption_mode": room.encryption_mode,
    }
    if is_admin_or_owner and room.resource:
        data["accesses"] = [
            ResourceAccessOut(
                id=acc.id,
                user=UserOut.model_validate(acc.user),
                resource=acc.resource_id,
                role=acc.role,
            ).model_dump()
            for acc in room.resource.accesses
        ]
    is_sip_available = (
        settings.ROOM_TELEPHONY_ENABLED or settings.ROOMKIT_ENABLED
    ) and not room.is_encrypted
    if can_bypass_lobby(room, user, effective_role):
        data["pin_code"] = room.pin_code if is_sip_available else None
    if livekit is not None:
        data["livekit"] = livekit
    return data


def _require_livekit_room_token(request: Request, room: Room, settings: Settings) -> Any:
    auth_header = request.headers.get("Authorization", "")
    token = extract_livekit_auth_token(auth_header)
    if not token:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="LiveKit room token required.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    try:
        claims = verify_livekit_bearer_token(token, settings)
    except Exception as exc:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="Invalid LiveKit token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    if getattr(claims.video, "room", None) != str(room.id):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Token is not valid for this room.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return claims


@router.get("/", response_model=PaginatedResponse[RoomOut])
async def list_rooms(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedResponse[RoomOut]:
    """List non-deleted rooms belonging to the current user."""
    if user is None:
        return PaginatedResponse(count=0, next=None, previous=None, results=[])

    base_stmt = (
        select(Room)
        .join(Resource, Room.resource_id == Resource.id)
        .join(ResourceAccess, ResourceAccess.resource_id == Resource.id)
        .where(ResourceAccess.user_id == user.id, Room.deleted_at.is_(None))
        .distinct()
    )
    total = int(
        (await db.execute(select(func.count()).select_from(base_stmt.subquery()))).scalar_one()
    )
    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            base_stmt.options(
                selectinload(Room.resource)
                .selectinload(Resource.accesses)
                .selectinload(ResourceAccess.user)
            )
            .order_by(Room.name)
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()
    results = [RoomOut.model_validate(_serialize_room(r, user, settings)) for r in rows]
    return PaginatedResponse(count=total, next=None, previous=None, results=results)


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def create_room(
    payload: RoomCreateIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Create a new meeting room and assign the creator as OWNER."""
    slug = _slugify(payload.name)
    if _is_uuid(slug):
        raise HoproAPIException(
            code="VALIDATION_ERROR",
            message=f'Room name "{payload.name}" is reserved.',
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    encryption_mode = payload.encryption_mode or (
        user.default_room_encryption_mode
        if settings.ENCRYPTION_ENABLED
        else EncryptionMode.NONE.value
    )
    if encryption_mode != EncryptionMode.NONE.value and not settings.ENCRYPTION_ENABLED:
        raise HoproAPIException(
            code="VALIDATION_ERROR",
            message="Encryption is not enabled on this server.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    access_level = (
        payload.access_level
        or user.default_room_access_level
        or settings.RESOURCE_DEFAULT_ACCESS_LEVEL
    )
    configuration = (
        payload.configuration.model_dump(exclude_none=True)
        if hasattr(payload.configuration, "model_dump")
        else (payload.configuration or user.default_room_configuration or {})
    )

    resource = Resource()
    db.add(resource)
    await db.flush()

    room = Room(
        resource_id=resource.id,
        name=payload.name,
        slug=slug,
        access_level=access_level,
        encryption_mode=encryption_mode,
        configuration=configuration,
    )
    db.add(room)
    db.add(
        ResourceAccess(
            resource_id=resource.id,
            user_id=user.id,
            role=RoleChoices.OWNER.value,
        )
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HoproAPIException(
            code="ROOM_CONFLICT",
            message="A room with this slug already exists.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc

    loaded = await _require_room(db, str(room.id))
    serialized = _serialize_room(loaded, user, settings, role=RoleChoices.OWNER.value)
    if payload.callback_id:
        await redis.set(
            f"room_creation_callback:{payload.callback_id}",
            json.dumps(serialized, default=str),
            ex=300,
        )
    return serialized


@router.post("/creation-callback/")
async def creation_callback(
    payload: CreationCallbackIn,
    redis: Redis = Depends(get_redis),
) -> dict[str, Any]:
    """Retrieve cached room creation metadata for iframe/popup flows."""
    raw = await redis.get(f"room_creation_callback:{payload.callback_id}")
    room_data = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw) if raw else None
    return {"status": "success", "room": room_data}


@router.post("/webhooks-livekit/")
async def webhooks_livekit(
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Receive and verify LiveKit server webhooks."""
    auth_token = request.headers.get("Authorization")
    if not auth_token:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="Authorization header missing.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    body_text = (await request.body()).decode("utf-8")
    try:
        event = verify_livekit_webhook(body_text, auth_token, settings)
    except Exception as exc:
        raise HoproAPIException(
            code="INVALID_WEBHOOK",
            message="Invalid LiveKit webhook payload.",
            status_code=status.HTTP_400_BAD_REQUEST,
        ) from exc

    room_name = getattr(event.room, "name", "") or getattr(event.egress_info, "room_name", "")
    if room_name.startswith(settings.CONNECTION_TEST_ROOM_PREFIX):
        return {"status": "success"}

    if event.event == "room_started" and _is_uuid(room_name):
        room = await _load_room(db, room_name)
        if room is not None and not room.is_deleted:
            room.last_started_at = datetime.now(UTC)
            await db.commit()
    elif event.event == "room_finished" and _is_uuid(room_name):
        await AsyncLobbyService(redis, settings).clear_room(UUID(room_name))

    return {"status": "success"}


@router.get("/{room_ref}/")
async def retrieve_room(
    room_ref: str,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Retrieve a room by UUID or slug, or describe an unregistered slug if allowed."""
    room = await _load_room(db, room_ref)
    if room is None:
        slug = _slugify(room_ref)
        if not settings.ALLOW_UNREGISTERED_ROOMS or not slug or _is_uuid(room_ref):
            raise HoproAPIException(
                code="NOT_FOUND",
                message="Room not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return {
            "id": None,
            "slug": slug,
            "access_level": RoomAccessLevel.PUBLIC.value,
            "encryption_mode": EncryptionMode.NONE.value,
        }
    if room.is_deleted:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Room not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _serialize_room(room, user, settings)


@router.put("/{room_ref}/", dependencies=[Depends(verify_csrf)])
@router.patch("/{room_ref}/", dependencies=[Depends(verify_csrf)])
async def update_room(
    room_ref: str,
    payload: RoomUpdateIn,
    response: Response,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Update room settings (admin or owner only) and sync metadata to active LiveKit room."""
    room = await _require_room(db, room_ref, for_update=True)
    role = _get_user_role(room, user)
    if role not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You must be administrator or owner of this room.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    updates = payload.model_dump(exclude_unset=True)
    if "encryption_mode" in updates and updates["encryption_mode"] != room.encryption_mode:
        if (
            updates["encryption_mode"] != EncryptionMode.NONE.value
            and not settings.ENCRYPTION_ENABLED
        ):
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Encryption is not enabled on this server.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    if "configuration" in updates:
        incoming_cfg = (
            updates["configuration"].model_dump(exclude_none=True)
            if hasattr(updates["configuration"], "model_dump")
            else (updates["configuration"] or {})
        )
        # Merge configuration keys to avoid concurrent partial updates wiping unrelated settings
        merged_cfg = dict(room.configuration or {})
        merged_cfg.update(incoming_cfg)
        updates["configuration"] = merged_cfg
    if "name" in updates and updates["name"]:
        room.slug = _slugify(updates["name"])

    for key, value in updates.items():
        setattr(room, key, value)

    await db.commit()
    refreshed = await _require_room(db, str(room.id))

    realtime_sync: str | None = None
    if "access_level" in updates or "configuration" in updates:
        try:
            realtime_sync = await sync_livekit_room_metadata(
                str(refreshed.id),
                access_level=refreshed.access_level,
                configuration=refreshed.configuration or {},
                settings=settings,
            )
        except LiveKitServiceError:
            realtime_sync = "failed"
        response.headers["X-Realtime-Sync"] = realtime_sync

    serialized = _serialize_room(refreshed, user, settings, role=role)
    if realtime_sync is not None:
        serialized["realtime_sync"] = realtime_sync
    return serialized


@router.delete(
    "/{room_ref}/",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_csrf)],
)
async def delete_room(
    room_ref: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Soft-delete a room (owner only) and attempt LiveKit cleanup."""
    room = await _require_room(db, room_ref)
    role = _get_user_role(room, user)
    if role != RoleChoices.OWNER.value:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only room owners can delete a room.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    room.deleted_at = datetime.now(UTC)
    await db.commit()
    try:
        await delete_livekit_room(str(room.id), settings)
    except Exception:  # noqa: S110
        pass
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{room_ref}/join/")
async def join_room(
    room_ref: str,
    payload: JoinRoomIn | None = None,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Join a room and obtain LiveKit token when allowed to bypass lobby."""
    username = payload.username if payload else None
    room = await _load_room(db, room_ref)

    if room is None:
        slug = _slugify(room_ref)
        if not settings.ALLOW_UNREGISTERED_ROOMS or not slug or _is_uuid(room_ref):
            raise HoproAPIException(
                code="NOT_FOUND",
                message="Room not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        lk = generate_livekit_config(
            room_id=slug,
            user=user,
            username=username,
            encryption_mode=EncryptionMode.NONE.value,
            settings=settings,
        )
        return {
            "id": None,
            "slug": slug,
            "access_level": RoomAccessLevel.PUBLIC.value,
            "encryption_mode": EncryptionMode.NONE.value,
            "livekit": lk,
        }

    if room.is_deleted:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Room not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    role = _get_user_role(room, user)
    livekit: dict[str, Any] | None = None
    if can_bypass_lobby(room, user, role):
        livekit = generate_livekit_config(
            room_id=str(room.id),
            user=user,
            username=username,
            configuration=room.configuration,
            role=role,
            encryption_mode=room.encryption_mode,
            settings=settings,
        )
    return _serialize_room(room, user, settings, role=role, livekit=livekit)


@router.post("/{room_ref}/request-entry/")
async def request_entry(
    room_ref: str,
    payload: RequestEntryIn,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Request or poll lobby entry for restricted/trusted rooms."""
    room = await _require_room(db, room_ref)
    parsed_pid: UUID | None = None
    if payload.participant_id:
        try:
            parsed_pid = unsign_participant_id(payload.participant_id, settings.SECRET_KEY)
        except ValueError as exc:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Invalid participant credential.",
                status_code=status.HTTP_400_BAD_REQUEST,
            ) from exc

    role = _get_user_role(room, user)
    lobby = AsyncLobbyService(redis, settings)
    participant, lk = await lobby.request_entry(
        room=room,
        user=user,
        role=role,
        username=payload.username,
        participant_id=parsed_pid,
    )
    if participant.status.value == "waiting":
        try:
            await send_livekit_room_data(
                str(room.id),
                {"type": settings.LOBBY_NOTIFICATION_TYPE},
                settings,
            )
        except Exception:  # noqa: S110
            pass

    return {
        **participant.to_dict(),
        "id": sign_participant_id(participant.id, settings.SECRET_KEY),
        "livekit": lk,
    }


@router.post("/{room_ref}/enter/", dependencies=[Depends(verify_csrf)])
async def allow_participant_to_enter(
    room_ref: str,
    payload: ParticipantEntryDecisionIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Accept or deny a waiting participant in the room lobby."""
    room = await _require_room(db, room_ref)
    role = _get_user_role(room, user)
    if role not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You are not allowed to manage the lobby.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if room.is_public:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Room has no lobby system.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    participant = await AsyncLobbyService(redis, settings).decide_entry(
        room_id=room.id,
        participant_id=str(payload.participant_id),
        allow_entry=payload.allow_entry,
    )
    if participant is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Participant not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return {"message": "Participant was updated."}


@router.get("/{room_ref}/waiting-participants/")
async def list_waiting_participants(
    room_ref: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, list[dict[str, str]]]:
    """List waiting lobby participants for a room."""
    room = await _require_room(db, room_ref)
    role = _get_user_role(room, user)
    if role not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You are not allowed to inspect waiting participants.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if room.is_public:
        return {"participants": []}
    waiting = await AsyncLobbyService(redis, settings).list_waiting(room.id)
    return {"participants": waiting}


@router.post(
    "/{room_ref}/start-recording/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def start_room_recording(
    room_ref: str,
    payload: StartRecordingIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Start a room recording if recording feature is enabled and room is unencrypted."""
    if not settings.RECORDING_ENABLE:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Recording feature is disabled.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    room = await _require_room(db, room_ref)
    role = _get_user_role(room, user)
    if role not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value) and not (
        settings.RECORDING_AUTHENTICATED_PARTICIPANTS_ENABLED
        and room.access_level in (RoomAccessLevel.PUBLIC.value, RoomAccessLevel.TRUSTED.value)
    ):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You are not allowed to start a recording.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    if room.is_encrypted:
        raise HoproAPIException(
            code="VALIDATION_ERROR",
            message="Recording is not available for encrypted rooms.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    recording = Recording(
        room_id=room.id,
        mode=payload.mode,
        options=payload.options or {},
        status=RecordingStatusChoices.INITIATED.value,
    )
    db.add(recording)
    try:
        await db.flush()
        db.add(
            RecordingAccess(
                recording_id=recording.id,
                user_id=user.id,
                role=(
                    RoleChoices.OWNER.value
                    if role in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value)
                    else RoleChoices.MEMBER.value
                ),
            )
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HoproAPIException(
            code="RECORDING_IN_PROGRESS",
            message=f"A recording is already in progress for room {room.slug}.",
            status_code=status.HTTP_409_CONFLICT,
        ) from exc

    return {"message": f"Recording successfully started for room {room.slug}"}


@router.post("/{room_ref}/stop-recording/", dependencies=[Depends(verify_csrf)])
async def stop_room_recording(
    room_ref: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Stop active recording in a room."""
    if not settings.RECORDING_ENABLE:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Recording feature is disabled.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    room = await _require_room(db, room_ref)
    role = _get_user_role(room, user)
    if role not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You are not allowed to stop a recording.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    stmt = select(Recording).where(
        Recording.room_id == room.id,
        Recording.status.in_(
            [RecordingStatusChoices.ACTIVE.value, RecordingStatusChoices.INITIATED.value]
        ),
    )
    recording = (await db.execute(stmt)).scalar_one_or_none()
    if recording is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="No active recording found for this room.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    recording.status = RecordingStatusChoices.STOPPED.value
    await db.commit()
    return {"message": f"Recording stopped for room {room.slug}."}


@router.post("/{room_ref}/invite/", dependencies=[Depends(verify_csrf)])
async def invite_to_room(
    room_ref: str,
    _payload: RoomInviteIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Send room invitations (requires room admin/owner privileges)."""
    room = await _require_room(db, room_ref)
    if _get_user_role(room, user) not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You must have privileges on room to perform this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return {"status": "success", "message": "invitations sent"}


@router.post("/{room_ref}/update-participant-role/", dependencies=[Depends(verify_csrf)])
async def update_participant_role(
    room_ref: str,
    payload: ParticipantRoleIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    """Promote or demote a participant in the room."""
    room = await _require_room(db, room_ref)
    if _get_user_role(room, user) not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You must have privileges on room to perform this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    if str(user.sub or user.id) == str(payload.participant_identity):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You cannot change your own role.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return {"status": "success", "role": payload.role}


def _map_livekit_error(exc: LiveKitServiceError) -> HoproAPIException:
    if isinstance(exc, LiveKitParticipantNotFoundError):
        return HoproAPIException(
            code="PARTICIPANT_NOT_FOUND",
            message="Participant is not connected to this room.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if isinstance(exc, LiveKitTrackNotFoundError):
        return HoproAPIException(
            code="TRACK_NOT_FOUND",
            message=str(exc),
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return HoproAPIException(
        code="LIVEKIT_UNAVAILABLE",
        message="LiveKit realtime service is temporarily unavailable.",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


@router.post("/{room_ref}/update-participant/", dependencies=[Depends(verify_csrf)])
async def update_participant(
    room_ref: str,
    payload: UpdateParticipantIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Update participant permissions, attributes, metadata, or name in LiveKit."""
    room = await _require_room(db, room_ref)
    if _get_user_role(room, user) not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You must have privileges on room to perform this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    perm_dict: dict[str, Any] | None = None
    if payload.permission is not None:
        forbidden = [
            f
            for f in settings.PARTICIPANT_FORBIDDEN_PERMISSION_FIELDS
            if getattr(payload.permission, f, None) is not None
        ]
        if forbidden:
            raise HoproAPIException(
                code="FORBIDDEN",
                message=f"Forbidden participant permissions: {', '.join(forbidden)}.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        perm_dict = payload.permission.model_dump(exclude_unset=True)

    try:
        await update_livekit_participant(
            str(room.id),
            str(payload.participant_identity),
            metadata=payload.metadata,
            attributes=payload.attributes,
            permission=perm_dict,
            name=payload.name,
            settings=settings,
        )
    except LiveKitServiceError as exc:
        raise _map_livekit_error(exc) from exc

    return {"status": "success"}


@router.post("/{room_ref}/lower-all-hands/", dependencies=[Depends(verify_csrf)])
async def lower_all_hands(
    room_ref: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Lower all currently raised hands in an active LiveKit room (moderators only)."""
    room = await _require_room(db, room_ref)
    if _get_user_role(room, user) not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You must have privileges on room to perform this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    try:
        result = await lower_all_livekit_hands(str(room.id), settings=settings)
    except LiveKitServiceError as exc:
        raise _map_livekit_error(exc) from exc

    return {
        "status": "partial" if result["failed"] else "success",
        **result,
    }


@router.post("/{room_ref}/mute-participant/", dependencies=[Depends(verify_csrf)])
async def mute_participant(
    room_ref: str,
    payload: MuteParticipantIn,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Mute a participant microphone track via LiveKit RoomService."""
    room = await _require_room(db, room_ref)
    role = _get_user_role(room, user)
    if role not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        if room.configuration.get("everyone_can_mute") is False:
            raise HoproAPIException(
                code="FORBIDDEN",
                message="Muting other participants is disabled.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        _require_livekit_room_token(request, room, settings)

    try:
        await mute_livekit_participant_track(
            str(room.id),
            str(payload.participant_identity),
            payload.track_sid,
            settings=settings,
        )
    except LiveKitServiceError as exc:
        raise _map_livekit_error(exc) from exc

    return {"status": "success"}


@router.post("/{room_ref}/remove-participant/", dependencies=[Depends(verify_csrf)])
async def remove_participant(
    room_ref: str,
    payload: RemoveParticipantIn,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Remove a participant from the active LiveKit room."""
    room = await _require_room(db, room_ref)
    if _get_user_role(room, user) not in (RoleChoices.OWNER.value, RoleChoices.ADMIN.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You must have privileges on room to perform this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    lobby = AsyncLobbyService(redis, settings)
    try:
        await remove_livekit_participant(
            str(room.id),
            str(payload.participant_identity),
            settings=settings,
        )
    except LiveKitParticipantNotFoundError as exc:
        # Clean up stale lobby state even if the participant already disconnected
        await lobby.clear_participant(room.id, str(payload.participant_identity))
        raise _map_livekit_error(exc) from exc
    except LiveKitServiceError as exc:
        raise _map_livekit_error(exc) from exc

    await lobby.clear_participant(room.id, str(payload.participant_identity))

    return {"status": "success"}


@router.post("/{room_ref}/toggle-hand/")
async def toggle_hand(
    room_ref: str,
    payload: RaiseHandIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Raise or lower current participant's hand (authenticated by LiveKit room token)."""
    room = await _require_room(db, room_ref)
    claims = _require_livekit_room_token(request, room, settings)
    identity = str(getattr(claims, "identity", "") or "")
    if not identity:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="LiveKit token is missing participant identity.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        res = await toggle_livekit_hand(
            str(room.id),
            identity,
            raised=payload.raised,
            settings=settings,
        )
    except LiveKitServiceError as exc:
        raise _map_livekit_error(exc) from exc

    return {"status": "success", **res}


@router.post("/{room_ref}/toggle-subtitle/")
async def toggle_subtitle(
    room_ref: str,
    _payload: ToggleSubtitleIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Enable/disable live subtitles for a LiveKit room participant."""
    if not settings.ROOM_SUBTITLE_ENABLED:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Subtitles are disabled.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    room = await _require_room(db, room_ref)
    _require_livekit_room_token(request, room, settings)
    return {"status": "success"}


@router.post("/{room_ref}/rename/")
async def rename_participant(
    room_ref: str,
    payload: RenameParticipantIn,
    request: Request,
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """Rename current participant inside a LiveKit room."""
    room = await _require_room(db, room_ref)
    if not settings.AUTHENTICATED_PARTICIPANTS_CAN_EDIT_DISPLAY_NAME and user is not None:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Authenticated participants cannot edit their display name.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    claims = _require_livekit_room_token(request, room, settings)
    identity = str(getattr(claims, "identity", "") or "")
    if not identity:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="LiveKit token is missing participant identity.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        await update_livekit_participant(
            str(room.id),
            identity,
            name=payload.name,
            settings=settings,
        )
    except LiveKitServiceError as exc:
        raise _map_livekit_error(exc) from exc

    return {"status": "success"}
