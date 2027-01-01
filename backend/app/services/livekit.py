"""LiveKit token minting, webhook verification, and async RoomService helpers."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import aiohttp
from livekit import api as livekit_api
from livekit.protocol import models as lk_models

from app.core.config import Settings, get_settings
from app.models.core import User

logger = logging.getLogger(__name__)

DEFAULT_LIVEKIT_TIMEOUT_SECONDS = 10.0

_TRACK_SOURCE_MAP: dict[str, int] = {
    "camera": int(lk_models.TrackSource.CAMERA),
    "microphone": int(lk_models.TrackSource.MICROPHONE),
    "screen_share": int(lk_models.TrackSource.SCREEN_SHARE),
    "screen_share_audio": int(lk_models.TrackSource.SCREEN_SHARE_AUDIO),
}


class LiveKitServiceError(Exception):
    """Base error raised when a LiveKit RoomService operation fails."""


class LiveKitParticipantNotFoundError(LiveKitServiceError):
    """Raised when the target participant is absent or disconnected from LiveKit."""


class LiveKitTrackNotFoundError(LiveKitServiceError):
    """Raised when the target published track is absent or not an allowed audio mic track."""


class LiveKitRoomNotFoundError(LiveKitServiceError):
    """Raised when the target LiveKit room does not exist or is inactive."""


def get_livekit_internal_url(settings: Settings | None = None) -> str:
    """Resolve the server-to-server LiveKit URL, preferring LIVEKIT_INTERNAL_URL."""
    cfg = settings or get_settings()
    return (cfg.LIVEKIT_INTERNAL_URL or cfg.LIVEKIT_API_URL or "").strip()


@asynccontextmanager
async def _livekit_client(
    settings: Settings | None = None,
    *,
    timeout_seconds: float | None = None,
) -> AsyncIterator[livekit_api.LiveKitAPI]:
    """Create a bounded-timeout LiveKitAPI client and guarantee cleanup."""
    cfg = settings or get_settings()
    url = get_livekit_internal_url(cfg)
    if not url or not cfg.LIVEKIT_API_KEY or not cfg.LIVEKIT_API_SECRET:
        raise LiveKitServiceError("LiveKit server configuration is incomplete.")

    effective_timeout = (
        timeout_seconds
        if timeout_seconds is not None
        else float(getattr(cfg, "LIVEKIT_API_TIMEOUT_SECONDS", DEFAULT_LIVEKIT_TIMEOUT_SECONDS))
    )
    lk = livekit_api.LiveKitAPI(
        url=url,
        api_key=cfg.LIVEKIT_API_KEY,
        api_secret=cfg.LIVEKIT_API_SECRET,
        timeout=aiohttp.ClientTimeout(total=effective_timeout),
    )
    try:
        yield lk
    finally:
        await lk.aclose()


def _is_not_found_error(exc: Exception) -> bool:
    return (
        isinstance(exc, livekit_api.TwirpError)
        and exc.code == livekit_api.TwirpErrorCode.NOT_FOUND
    )


def _to_track_source_enums(sources: list[str | int]) -> list[int]:
    enums: list[int] = []
    for src in sources:
        if isinstance(src, int):
            enums.append(src)
        else:
            mapped = _TRACK_SOURCE_MAP.get(str(src).strip().lower())
            if mapped is not None:
                enums.append(mapped)
    return enums


def _build_participant_permission(
    perm_update: dict[str, Any],
    existing: Any | None = None,
) -> lk_models.ParticipantPermission:
    """Merge partial permission fields onto existing LiveKit ParticipantPermission."""
    kwargs: dict[str, Any] = {}
    if existing is not None:
        kwargs = {
            "can_subscribe": existing.can_subscribe,
            "can_publish": existing.can_publish,
            "can_publish_data": existing.can_publish_data,
            "can_publish_sources": list(existing.can_publish_sources),
            "hidden": existing.hidden,
            "recorder": existing.recorder,
            "can_update_metadata": existing.can_update_metadata,
            "agent": existing.agent,
            "can_subscribe_metrics": existing.can_subscribe_metrics,
        }

    for key, val in perm_update.items():
        if val is None:
            continue
        if key == "can_publish_sources":
            kwargs[key] = _to_track_source_enums(val)
        else:
            kwargs[key] = val

    return lk_models.ParticipantPermission(**kwargs)


def generate_participant_color(identity: str) -> str:
    """Generate a deterministic HSL color from a participant identity."""
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()
    seed = int(digest[:4], 16)
    rng = random.Random(seed)  # noqa: S311
    hue = rng.randint(0, 360)
    saturation = rng.randint(50, 75)
    lightness = rng.randint(25, 60)
    return f"hsl({hue}, {saturation}%, {lightness}%)"


def get_publish_sources(
    role: str | None,
    room_sources: list[str] | None = None,
    settings: Settings | None = None,
) -> list[str]:
    """Return allowed publish sources for a room participant."""
    cfg = settings or get_settings()
    if room_sources is None or role in ("owner", "administrator"):
        return list(cfg.LIVEKIT_DEFAULT_SOURCES)
    return list(room_sources)


def generate_livekit_token(
    *,
    room: str,
    user: User | None,
    username: str | None = None,
    color: str | None = None,
    sources: list[str] | None = None,
    role: str | None = None,
    participant_id: str | None = None,
    ttl: timedelta | None = None,
    encryption_mode: str | None = None,
    settings: Settings | None = None,
) -> str:
    """Mint a LiveKit JWT AccessToken using `livekit-api`."""
    cfg = settings or get_settings()
    is_admin_or_owner = role in ("owner", "administrator")
    allowed_sources = get_publish_sources(role, sources, cfg)

    grants = livekit_api.VideoGrants(
        room=room,
        room_join=True,
        room_admin=is_admin_or_owner,
        can_update_own_metadata=False,
        can_publish=bool(allowed_sources),
        can_publish_sources=allowed_sources,
        can_subscribe=True,
    )

    if user is None:
        identity = participant_id or str(uuid4())
        default_username = "Anonymous"
        is_authenticated = False
    else:
        identity = str(user.sub or user.id)
        default_username = user.full_name or user.email or str(user.id)
        is_authenticated = True

    chosen_color = color or generate_participant_color(identity)
    can_edit = cfg.AUTHENTICATED_PARTICIPANTS_CAN_EDIT_DISPLAY_NAME or not is_authenticated
    display_name = (username or default_username) if can_edit else default_username

    token = (
        livekit_api.AccessToken(
            api_key=cfg.LIVEKIT_API_KEY,
            api_secret=cfg.LIVEKIT_API_SECRET,
        )
        .with_grants(grants)
        .with_identity(identity)
        .with_name(display_name)
        .with_attributes(
            {
                "color": chosen_color,
                "room_role": role or "",
                "is_authenticated": "true" if is_authenticated else "false",
            }
        )
    )
    if ttl is not None:
        token = token.with_ttl(ttl)
    if encryption_mode is not None:
        token = token.with_room_config(
            livekit_api.RoomConfiguration(
                metadata=json.dumps({"encryption_mode": encryption_mode})
            )
        )
    return token.to_jwt()


def generate_livekit_config(
    *,
    room_id: str,
    user: User | None,
    username: str | None = None,
    role: str | None = None,
    color: str | None = None,
    configuration: dict[str, Any] | None = None,
    participant_id: str | None = None,
    encryption_mode: str | None = None,
    ttl: timedelta | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Return `{url, room, token}` payload expected by frontend LiveKit client."""
    cfg = settings or get_settings()
    sources = configuration.get("can_publish_sources") if configuration else None
    return {
        "url": cfg.LIVEKIT_API_URL,
        "room": room_id,
        "token": generate_livekit_token(
            room=room_id,
            user=user,
            username=username,
            color=color,
            sources=sources,
            role=role,
            participant_id=participant_id,
            ttl=ttl,
            encryption_mode=encryption_mode,
            settings=cfg,
        ),
    }


def verify_livekit_webhook(
    body: str,
    auth_token: str,
    settings: Settings | None = None,
) -> Any:
    """Verify LiveKit webhook JWT signature and parse WebhookEvent."""
    cfg = settings or get_settings()
    verifier = livekit_api.TokenVerifier(cfg.LIVEKIT_API_KEY, cfg.LIVEKIT_API_SECRET)
    receiver = livekit_api.WebhookReceiver(verifier)
    return receiver.receive(body, auth_token)


_LIVEKIT_AUTH_SCHEMES = ("x-livekit-token ", "bearer ")


def extract_livekit_auth_token(auth_header: str | None) -> str | None:
    """Extract raw JWT from `Authorization: X-LiveKit-Token <jwt>` (or `Bearer <jwt>`).

    Frontend clients use `X-LiveKit-Token` so LiveKit room tokens never collide with
    application `Bearer` JWTs. `Bearer` remains accepted for backward compatibility.
    """
    if not auth_header:
        return None
    stripped = auth_header.strip()
    lower = stripped.lower()
    for prefix in _LIVEKIT_AUTH_SCHEMES:
        if lower.startswith(prefix):
            token = stripped[len(prefix) :].strip()
            return token or None
    return None


def verify_livekit_bearer_token(
    token: str,
    settings: Settings | None = None,
) -> Any:
    """Verify a client-supplied LiveKit room JWT (`X-LiveKit-Token` or `Bearer`)."""
    cfg = settings or get_settings()
    verifier = livekit_api.TokenVerifier(cfg.LIVEKIT_API_KEY, cfg.LIVEKIT_API_SECRET)
    return verifier.verify(token)


async def get_livekit_participant(
    room_name: str,
    identity: str,
    settings: Settings | None = None,
) -> Any:
    """Fetch a connected participant from LiveKit, raising NotFound if absent/disconnected."""
    async with _livekit_client(settings) as lk:
        try:
            participant = await lk.room.get_participant(
                livekit_api.RoomParticipantIdentity(room=room_name, identity=identity)
            )
        except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
            if _is_not_found_error(exc):
                raise LiveKitParticipantNotFoundError(
                    "Participant is not connected to this room."
                ) from exc
            logger.warning(
                "LiveKit get_participant failed for room=%s identity=%s: %s",
                room_name,
                identity,
                type(exc).__name__,
            )
            raise LiveKitServiceError("Unable to query participant state from LiveKit.") from exc

    if getattr(participant, "state", None) == lk_models.ParticipantInfo.State.DISCONNECTED:
        raise LiveKitParticipantNotFoundError("Participant is disconnected.")
    return participant


async def update_livekit_participant(
    room_name: str,
    identity: str,
    *,
    metadata: dict[str, Any] | None = None,
    attributes: dict[str, Any] | None = None,
    permission: dict[str, Any] | None = None,
    name: str | None = None,
    settings: Settings | None = None,
) -> Any:
    """Update LiveKit participant attributes, metadata, permissions, or display name."""
    async with _livekit_client(settings) as lk:
        try:
            existing_perm = None
            if permission is not None:
                current = await lk.room.get_participant(
                    livekit_api.RoomParticipantIdentity(room=room_name, identity=identity)
                )
                if getattr(current, "state", None) == lk_models.ParticipantInfo.State.DISCONNECTED:
                    raise LiveKitParticipantNotFoundError("Participant is disconnected.")
                existing_perm = getattr(current, "permission", None)

            req_kwargs: dict[str, Any] = {
                "room": room_name,
                "identity": identity,
            }
            if metadata is not None:
                req_kwargs["metadata"] = json.dumps(metadata)
            if attributes is not None:
                req_kwargs["attributes"] = {
                    str(k): "" if v is None else str(v) for k, v in attributes.items()
                }
            if permission is not None:
                req_kwargs["permission"] = _build_participant_permission(
                    permission, existing=existing_perm
                )
            if name is not None:
                req_kwargs["name"] = name

            return await lk.room.update_participant(
                livekit_api.UpdateParticipantRequest(**req_kwargs)
            )
        except LiveKitParticipantNotFoundError:
            raise
        except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
            if _is_not_found_error(exc):
                raise LiveKitParticipantNotFoundError(
                    "Participant is not connected to this room."
                ) from exc
            logger.warning(
                "LiveKit update_participant failed for room=%s identity=%s: %s",
                room_name,
                identity,
                type(exc).__name__,
            )
            raise LiveKitServiceError("Unable to update participant in LiveKit.") from exc


async def toggle_livekit_hand(
    room_name: str,
    identity: str,
    *,
    raised: bool,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Raise or lower a participant's hand via the LiveKit `handRaisedAt` attribute."""
    async with _livekit_client(settings) as lk:
        try:
            participant = await lk.room.get_participant(
                livekit_api.RoomParticipantIdentity(room=room_name, identity=identity)
            )
            if getattr(participant, "state", None) == lk_models.ParticipantInfo.State.DISCONNECTED:
                raise LiveKitParticipantNotFoundError("Participant is disconnected.")

            existing_attrs = dict(getattr(participant, "attributes", {}) or {})
            existing_hand = existing_attrs.get("handRaisedAt", "")

            if raised:
                # Preserve existing timestamp on duplicate raise requests to keep queue order
                hand_raised_at = existing_hand if existing_hand else datetime.now(UTC).isoformat()
            else:
                hand_raised_at = ""

            await lk.room.update_participant(
                livekit_api.UpdateParticipantRequest(
                    room=room_name,
                    identity=identity,
                    attributes={"handRaisedAt": hand_raised_at},
                )
            )
            return {"raised": raised, "hand_raised_at": hand_raised_at}
        except LiveKitParticipantNotFoundError:
            raise
        except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
            if _is_not_found_error(exc):
                raise LiveKitParticipantNotFoundError(
                    "Participant is not connected to this room."
                ) from exc
            logger.warning(
                "LiveKit toggle_hand failed for room=%s identity=%s: %s",
                room_name,
                identity,
                type(exc).__name__,
            )
            raise LiveKitServiceError("Unable to update hand state in LiveKit.") from exc


async def lower_all_livekit_hands(
    room_name: str,
    *,
    max_concurrency: int = 5,
    settings: Settings | None = None,
) -> dict[str, list[str]]:
    """Lower all currently raised hands in a LiveKit room with bounded concurrency."""
    async with _livekit_client(settings) as lk:
        try:
            resp = await lk.room.list_participants(
                livekit_api.ListParticipantsRequest(room=room_name)
            )
        except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
            if _is_not_found_error(exc):
                return {"lowered": [], "disconnected": [], "failed": []}
            logger.warning(
                "LiveKit list_participants failed for room=%s: %s",
                room_name,
                type(exc).__name__,
            )
            raise LiveKitServiceError("Unable to list participants from LiveKit.") from exc

        targets = [
            p.identity
            for p in getattr(resp, "participants", [])
            if getattr(p, "state", None) != lk_models.ParticipantInfo.State.DISCONNECTED
            and bool((getattr(p, "attributes", {}) or {}).get("handRaisedAt"))
        ]
        if not targets:
            return {"lowered": [], "disconnected": [], "failed": []}

        sem = asyncio.Semaphore(max(1, max_concurrency))
        lowered: list[str] = []
        disconnected: list[str] = []
        failed: list[str] = []

        async def _clear_one(pid: str) -> None:
            async with sem:
                try:
                    await lk.room.update_participant(
                        livekit_api.UpdateParticipantRequest(
                            room=room_name,
                            identity=pid,
                            attributes={"handRaisedAt": ""},
                        )
                    )
                    lowered.append(pid)
                except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
                    if _is_not_found_error(exc):
                        disconnected.append(pid)
                    else:
                        failed.append(pid)

        await asyncio.gather(*(_clear_one(pid) for pid in targets))
        return {"lowered": lowered, "disconnected": disconnected, "failed": failed}


async def mute_livekit_participant_track(
    room_name: str,
    identity: str,
    track_sid: str,
    *,
    settings: Settings | None = None,
) -> None:
    """Mute a participant's active microphone audio publication (never unmute or mute screen audio)."""
    async with _livekit_client(settings) as lk:
        try:
            participant = await lk.room.get_participant(
                livekit_api.RoomParticipantIdentity(room=room_name, identity=identity)
            )
            if getattr(participant, "state", None) == lk_models.ParticipantInfo.State.DISCONNECTED:
                raise LiveKitParticipantNotFoundError("Participant is disconnected.")

            tracks = list(getattr(participant, "tracks", []) or [])
            target = next((t for t in tracks if getattr(t, "sid", "") == track_sid), None)
            if target is None:
                raise LiveKitTrackNotFoundError(
                    "Participant does not have an active microphone track with this ID."
                )

            source = getattr(target, "source", None)
            if source != lk_models.TrackSource.MICROPHONE:
                raise LiveKitTrackNotFoundError(
                    "Only microphone audio tracks can be muted remotely."
                )

            await lk.room.mute_published_track(
                livekit_api.MuteRoomTrackRequest(
                    room=room_name,
                    identity=identity,
                    track_sid=track_sid,
                    muted=True,
                )
            )
        except (LiveKitParticipantNotFoundError, LiveKitTrackNotFoundError):
            raise
        except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
            if _is_not_found_error(exc):
                raise LiveKitParticipantNotFoundError(
                    "Participant is not connected to this room."
                ) from exc
            logger.warning(
                "LiveKit mute_published_track failed for room=%s identity=%s: %s",
                room_name,
                identity,
                type(exc).__name__,
            )
            raise LiveKitServiceError("Unable to mute participant microphone in LiveKit.") from exc


async def remove_livekit_participant(
    room_name: str,
    identity: str,
    *,
    settings: Settings | None = None,
) -> None:
    """Disconnect/remove a participant from an active LiveKit room."""
    async with _livekit_client(settings) as lk:
        try:
            await lk.room.remove_participant(
                livekit_api.RoomParticipantIdentity(room=room_name, identity=identity)
            )
        except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
            if _is_not_found_error(exc):
                raise LiveKitParticipantNotFoundError(
                    "Participant is not connected to this room."
                ) from exc
            logger.warning(
                "LiveKit remove_participant failed for room=%s identity=%s: %s",
                room_name,
                identity,
                type(exc).__name__,
            )
            raise LiveKitServiceError("Unable to remove participant from LiveKit.") from exc


async def sync_livekit_room_metadata(
    room_name: str,
    *,
    access_level: str | None = None,
    configuration: dict[str, Any] | None = None,
    settings: Settings | None = None,
) -> str:
    """Merge room access/configuration into LiveKit room metadata if the room is active.

    Returns `"synced"` when LiveKit metadata was updated, or `"inactive"` when no
    active LiveKit room exists for `room_name`. Raises `LiveKitServiceError` on
    propagation failure so callers can distinguish DB persistence from realtime sync.
    """
    async with _livekit_client(settings) as lk:
        try:
            rooms_resp = await lk.room.list_rooms(
                livekit_api.ListRoomsRequest(names=[room_name])
            )
            active_rooms = list(getattr(rooms_resp, "rooms", []) or [])
            if not active_rooms:
                return "inactive"

            raw_meta = getattr(active_rooms[0], "metadata", "") or ""
            merged: dict[str, Any] = {}
            if raw_meta:
                try:
                    parsed = json.loads(raw_meta)
                    if isinstance(parsed, dict):
                        merged.update(parsed)
                except ValueError:
                    pass

            if access_level is not None:
                merged["access_level"] = access_level
            if configuration is not None:
                merged["configuration"] = configuration

            await lk.room.update_room_metadata(
                livekit_api.UpdateRoomMetadataRequest(
                    room=room_name,
                    metadata=json.dumps(merged),
                )
            )
            return "synced"
        except (livekit_api.TwirpError, TimeoutError, aiohttp.ClientError) as exc:
            logger.warning(
                "LiveKit update_room_metadata failed for room=%s: %s",
                room_name,
                type(exc).__name__,
            )
            raise LiveKitServiceError(
                "Unable to synchronize room settings to LiveKit."
            ) from exc


async def send_livekit_room_data(
    room_name: str,
    payload: dict[str, Any],
    settings: Settings | None = None,
) -> None:
    """Send reliable data packet to LiveKit room participants if room is live."""
    try:
        async with _livekit_client(settings) as lk:
            rooms_resp = await lk.room.list_rooms(
                livekit_api.ListRoomsRequest(names=[room_name])
            )
            if not rooms_resp.rooms:
                return
            await lk.room.send_data(
                livekit_api.SendDataRequest(
                    room=room_name,
                    data=json.dumps(payload).encode("utf-8"),
                    kind=livekit_api.DataPacket.Kind.RELIABLE,
                )
            )
    except LiveKitServiceError:
        return


async def delete_livekit_room(
    room_name: str,
    settings: Settings | None = None,
) -> None:
    """Delete a LiveKit room when soft-deleting in Postgres."""
    async with _livekit_client(settings) as lk:
        await lk.room.delete_room(livekit_api.DeleteRoomRequest(room=room_name))
