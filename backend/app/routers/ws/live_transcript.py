"""Native FastAPI WebSocket consumer for real-time HopRo meeting transcripts."""

import asyncio
import contextlib
import json
from typing import Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import _authenticate_bearer, _load_user_by_id, get_db
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import (
    check_meeting_content_access,
    get_or_create_profile,
    resolve_meeting_by_ref,
)
from app.core.sessions import RedisSessionStore
from app.models.core import User
from app.services.hopro_domain import meeting_ws_channel

router = APIRouter(tags=["hopro-ws"])

WS_CLOSE_UNAUTHORIZED = 4403


async def _get_ws_redis(websocket: WebSocket, settings: Settings) -> Redis:
    redis_client: Redis | None = getattr(websocket.app.state, "redis", None)
    if redis_client is None:
        redis_client = Redis.from_url(
            settings.effective_session_redis_url, decode_responses=False
        )
        websocket.app.state.redis = redis_client
    return redis_client


async def _authenticate_websocket(
    websocket: WebSocket,
    db: AsyncSession,
    redis: Redis,
    settings: Settings,
) -> User | None:
    token = websocket.query_params.get("token", "").strip()
    if not token:
        auth_header = websocket.headers.get("Authorization", "")
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()

    if token:
        try:
            user, _ = await _authenticate_bearer(token, db, settings)
            if user is not None:
                return user
        except HoproAPIException:
            return None

    session_id = websocket.cookies.get(settings.SESSION_COOKIE_NAME)
    if session_id:
        store = RedisSessionStore(redis, settings)
        session_data = await store.get_session(session_id)
        if session_data is not None:
            return await _load_user_by_id(db, session_data.user_id)

    return None


@router.websocket("/ws/hopro/meetings/{meeting_id}/live/")
async def live_transcript_ws(
    websocket: WebSocket,
    meeting_id: str,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> None:
    """Authenticate meeting participant, subscribe to Redis pub/sub, and stream events."""
    redis = await _get_ws_redis(websocket, settings)
    user = await _authenticate_websocket(websocket, db, redis, settings)
    if user is None:
        await websocket.accept()
        await websocket.close(code=WS_CLOSE_UNAUTHORIZED)
        return

    profile = await get_or_create_profile(db, user)
    user.hopro_profile = profile
    if profile.must_change_password:
        await websocket.accept()
        await websocket.close(code=WS_CLOSE_UNAUTHORIZED)
        return

    try:
        meeting = await resolve_meeting_by_ref(db, meeting_id)
        await check_meeting_content_access(db, user, meeting)
    except HoproAPIException:
        await websocket.accept()
        await websocket.close(code=WS_CLOSE_UNAUTHORIZED)
        return

    await websocket.accept()
    channel = meeting_ws_channel(str(meeting.id))
    pubsub = redis.pubsub()
    await pubsub.subscribe(channel)

    async def _forward_pubsub() -> None:
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if msg is not None and msg.get("type") == "message":
                raw_data: Any = msg.get("data")
                if isinstance(raw_data, bytes):
                    raw_data = raw_data.decode("utf-8")
                await websocket.send_text(str(raw_data))
            await asyncio.sleep(0.05)

    forward_task = asyncio.create_task(_forward_pubsub())
    try:
        while True:
            raw_text = await websocket.receive_text()
            try:
                msg = json.loads(raw_text)
            except json.JSONDecodeError:
                continue
            if isinstance(msg, dict) and msg.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        forward_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await forward_task
        with contextlib.suppress(Exception):
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()
