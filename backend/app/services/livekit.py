"""LiveKit token minting, webhook verification, and async RoomService helpers."""

import hashlib
import json
import random
from datetime import timedelta
from typing import Any
from uuid import uuid4

from livekit import api as livekit_api

from app.core.config import Settings, get_settings
from app.models.core import User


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


def verify_livekit_bearer_token(
    token: str,
    settings: Settings | None = None,
) -> Any:
    """Verify a client-supplied LiveKit room JWT (`Authorization: Bearer`)."""
    cfg = settings or get_settings()
    verifier = livekit_api.TokenVerifier(cfg.LIVEKIT_API_KEY, cfg.LIVEKIT_API_SECRET)
    return verifier.verify(token)


async def send_livekit_room_data(
    room_name: str,
    payload: dict[str, Any],
    settings: Settings | None = None,
) -> None:
    """Send reliable data packet to LiveKit room participants if room is live."""
    cfg = settings or get_settings()
    if not cfg.LIVEKIT_API_URL or not cfg.LIVEKIT_API_KEY:
        return

    lk = livekit_api.LiveKitAPI(
        url=cfg.LIVEKIT_API_URL,
        api_key=cfg.LIVEKIT_API_KEY,
        api_secret=cfg.LIVEKIT_API_SECRET,
    )
    try:
        rooms_resp = await lk.room.list_rooms(livekit_api.ListRoomsRequest(names=[room_name]))
        if not rooms_resp.rooms:
            return
        await lk.room.send_data(
            livekit_api.SendDataRequest(
                room=room_name,
                data=json.dumps(payload).encode("utf-8"),
                kind=livekit_api.DataPacket.Kind.RELIABLE,
            )
        )
    finally:
        await lk.aclose()


async def delete_livekit_room(
    room_name: str,
    settings: Settings | None = None,
) -> None:
    """Delete a LiveKit room when soft-deleting in Postgres."""
    cfg = settings or get_settings()
    if not cfg.LIVEKIT_API_URL or not cfg.LIVEKIT_API_KEY:
        return

    lk = livekit_api.LiveKitAPI(
        url=cfg.LIVEKIT_API_URL,
        api_key=cfg.LIVEKIT_API_KEY,
        api_secret=cfg.LIVEKIT_API_SECRET,
    )
    try:
        await lk.room.delete_room(livekit_api.DeleteRoomRequest(room=room_name))
    finally:
        await lk.aclose()
