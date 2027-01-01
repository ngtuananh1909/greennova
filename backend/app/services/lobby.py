"""Async Redis lobby waiting-room service."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from redis.asyncio import Redis

from app.core.config import Settings, get_settings
from app.models.core import Room, RoomAccessLevel, User
from app.services.livekit import generate_livekit_config, generate_participant_color


class LobbyParticipantStatus(StrEnum):
    """States of a participant waiting for entry into a room."""

    UNKNOWN = "unknown"
    WAITING = "waiting"
    ACCEPTED = "accepted"
    DENIED = "denied"


@dataclass
class LobbyParticipant:
    """Participant stored in Redis lobby state."""

    id: str
    username: str
    color: str
    status: LobbyParticipantStatus
    entered_at: str

    def to_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "username": self.username,
            "color": self.color,
            "status": self.status.value,
            "entered_at": self.entered_at,
        }

    @classmethod
    def from_raw(cls, raw: str | bytes) -> LobbyParticipant:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        data = json.loads(raw)
        return cls(
            id=data["id"],
            username=data["username"],
            color=data["color"],
            status=LobbyParticipantStatus(data.get("status", "unknown")),
            entered_at=data["entered_at"],
        )


def can_bypass_lobby(room: Room, user: User | None, role: str | None) -> bool:
    """Check whether a user can enter a room directly without waiting in the lobby."""
    if room.is_public:
        return True
    if room.access_level == RoomAccessLevel.TRUSTED.value and user is not None:
        return True
    if (
        room.access_level == RoomAccessLevel.RESTRICTED.value
        and user is not None
        and role is not None
    ):
        return True
    return False


class AsyncLobbyService:
    """Async Redis implementation of the room waiting lobby."""

    def __init__(self, redis_client: Redis, settings: Settings | None = None) -> None:
        self._redis = redis_client
        self._settings = settings or get_settings()

    def _entry_key(self, room_id: uuid.UUID, participant_id: str) -> str:
        return f"{self._settings.LOBBY_KEY_PREFIX}:{room_id!s}:{participant_id}"

    def _index_key(self, room_id: uuid.UUID) -> str:
        return f"{self._settings.LOBBY_KEY_PREFIX}:index:{room_id!s}"

    async def request_entry(
        self,
        *,
        room: Room,
        user: User | None,
        role: str | None,
        username: str,
        participant_id: uuid.UUID | None = None,
    ) -> tuple[LobbyParticipant, dict[str, Any] | None]:
        """Register or refresh a waiting participant and return LiveKit config if accepted."""
        participant: LobbyParticipant | None = None
        if participant_id is not None:
            raw = await self._redis.get(self._entry_key(room.id, str(participant_id)))
            if raw:
                participant = LobbyParticipant.from_raw(raw)

        is_new = participant is None
        if participant is None:
            pid = str(uuid.uuid4())
            participant = LobbyParticipant(
                id=pid,
                username=username,
                color=generate_participant_color(pid),
                status=LobbyParticipantStatus.WAITING,
                entered_at=datetime.now(UTC).isoformat(),
            )

        if can_bypass_lobby(room, user, role):
            if not is_new:
                await self.clear_participant(room.id, participant.id)
            participant.status = LobbyParticipantStatus.ACCEPTED
            lk = generate_livekit_config(
                room_id=str(room.id),
                user=user,
                username=participant.username,
                color=participant.color,
                configuration=room.configuration,
                participant_id=participant.id,
                role=role,
                encryption_mode=room.encryption_mode,
                settings=self._settings,
            )
            return participant, lk

        if is_new:
            await self._redis.set(
                self._entry_key(room.id, participant.id),
                json.dumps(participant.to_dict()),
                ex=self._settings.LOBBY_WAITING_TIMEOUT,
            )
            await self._redis.sadd(self._index_key(room.id), participant.id)
            await self._redis.expire(
                self._index_key(room.id), self._settings.LOBBY_ACCEPTED_TIMEOUT
            )
            return participant, None

        if participant.status == LobbyParticipantStatus.WAITING:
            await self._redis.expire(
                self._entry_key(room.id, participant.id),
                self._settings.LOBBY_WAITING_TIMEOUT,
            )
            await self._redis.expire(
                self._index_key(room.id), self._settings.LOBBY_ACCEPTED_TIMEOUT
            )
            return participant, None

        if participant.status == LobbyParticipantStatus.ACCEPTED:
            lk = generate_livekit_config(
                room_id=str(room.id),
                user=user,
                username=participant.username,
                color=participant.color,
                configuration=room.configuration,
                participant_id=participant.id,
                role=role,
                encryption_mode=room.encryption_mode,
                settings=self._settings,
            )
            return participant, lk

        return participant, None

    async def list_waiting(self, room_id: uuid.UUID) -> list[dict[str, str]]:
        """List all active waiting participants for a room."""
        raw_ids = await self._redis.smembers(self._index_key(room_id))
        if not raw_ids:
            return []

        member_ids = [m.decode("utf-8") if isinstance(m, bytes) else str(m) for m in raw_ids]
        keys = [self._entry_key(room_id, pid) for pid in member_ids]
        values = await self._redis.mget(keys)

        waiting: list[dict[str, str]] = []
        dead_ids: list[str] = []
        for pid, raw in zip(member_ids, values, strict=True):
            if raw is None:
                dead_ids.append(pid)
                continue
            try:
                p = LobbyParticipant.from_raw(raw)
            except (KeyError, ValueError, TypeError):
                dead_ids.append(pid)
                continue
            if p.status == LobbyParticipantStatus.WAITING:
                waiting.append(p.to_dict())

        if dead_ids:
            await self._redis.srem(self._index_key(room_id), *dead_ids)

        waiting.sort(key=lambda item: item["entered_at"], reverse=True)
        return waiting

    async def decide_entry(
        self,
        *,
        room_id: uuid.UUID,
        participant_id: str,
        allow_entry: bool,
    ) -> LobbyParticipant | None:
        """Accept or deny a waiting participant."""
        key = self._entry_key(room_id, participant_id)
        raw = await self._redis.get(key)
        if not raw:
            return None
        participant = LobbyParticipant.from_raw(raw)
        participant.status = (
            LobbyParticipantStatus.ACCEPTED if allow_entry else LobbyParticipantStatus.DENIED
        )
        ttl = (
            self._settings.LOBBY_ACCEPTED_TIMEOUT
            if allow_entry
            else self._settings.LOBBY_DENIED_TIMEOUT
        )
        await self._redis.set(key, json.dumps(participant.to_dict()), ex=ttl)
        await self._redis.expire(self._index_key(room_id), self._settings.LOBBY_ACCEPTED_TIMEOUT)
        return participant

    async def clear_participant(self, room_id: uuid.UUID, participant_id: str) -> None:
        await self._redis.delete(self._entry_key(room_id, participant_id))
        await self._redis.srem(self._index_key(room_id), participant_id)

    async def clear_room(self, room_id: uuid.UUID) -> None:
        raw_ids = await self._redis.smembers(self._index_key(room_id))
        if raw_ids:
            member_ids = [
                m.decode("utf-8") if isinstance(m, bytes) else str(m) for m in raw_ids
            ]
            await self._redis.delete(*(self._entry_key(room_id, pid) for pid in member_ids))
        await self._redis.delete(self._index_key(room_id))
