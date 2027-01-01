"""Async Redis HttpOnly session store compatible with `meet_sessionid` cookie."""

from __future__ import annotations

import json
import secrets
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Response
from redis.asyncio import Redis

from app.core.config import Settings, get_settings
from app.core.security import generate_csrf_token


@dataclass
class SessionData:
    """Server-side session payload persisted in Redis."""

    session_id: str
    user_id: str
    auth_source: str = "employee_id"
    csrf_token: str = ""
    oidc_id_token: str | None = None
    created_at: str = ""
    expires_at: str = ""

    def to_json(self) -> str:
        """Serialize session payload to JSON."""
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, raw: str | bytes) -> SessionData:
        """Deserialize session payload from Redis."""
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        data: dict[str, Any] = json.loads(raw)
        return cls(
            session_id=data["session_id"],
            user_id=data["user_id"],
            auth_source=data.get("auth_source", "employee_id"),
            csrf_token=data.get("csrf_token", ""),
            oidc_id_token=data.get("oidc_id_token"),
            created_at=data.get("created_at", ""),
            expires_at=data.get("expires_at", ""),
        )


class RedisSessionStore:
    """Async Redis store for `meet_sessionid` HttpOnly sessions."""

    def __init__(self, redis_client: Redis, settings: Settings | None = None) -> None:
        self._redis = redis_client
        self._settings = settings or get_settings()

    def _key(self, session_id: str) -> str:
        return f"{self._settings.SESSION_KEY_PREFIX}:{session_id}"

    async def create_session(
        self,
        user_id: str,
        *,
        auth_source: str = "employee_id",
        oidc_id_token: str | None = None,
        ttl_seconds: int | None = None,
    ) -> SessionData:
        """Create and persist a new Redis session with a fresh CSRF token."""
        ttl = ttl_seconds or self._settings.SESSION_COOKIE_AGE
        now = datetime.now(UTC)
        session = SessionData(
            session_id=secrets.token_urlsafe(32),
            user_id=str(user_id),
            auth_source=auth_source,
            csrf_token=generate_csrf_token(),
            oidc_id_token=oidc_id_token,
            created_at=now.isoformat(),
            expires_at=(now + timedelta(seconds=ttl)).isoformat(),
        )
        await self._redis.set(self._key(session.session_id), session.to_json(), ex=ttl)
        return session

    async def get_session(self, session_id: str | None) -> SessionData | None:
        """Fetch an active session from Redis or return None."""
        if not session_id:
            return None
        raw = await self._redis.get(self._key(session_id))
        if not raw:
            return None
        try:
            return SessionData.from_json(raw)
        except (KeyError, ValueError, TypeError):
            return None

    async def refresh_session(self, session_id: str, ttl_seconds: int | None = None) -> bool:
        """Extend expiration of an existing session."""
        ttl = ttl_seconds or self._settings.SESSION_COOKIE_AGE
        return bool(await self._redis.expire(self._key(session_id), ttl))

    async def delete_session(self, session_id: str | None) -> None:
        """Revoke a session in Redis."""
        if session_id:
            await self._redis.delete(self._key(session_id))

    async def create_ephemeral_state(
        self, key: str, payload: dict[str, Any], ttl: int = 600
    ) -> None:
        """Store short-lived OIDC state/PKCE payload in Redis."""
        await self._redis.set(
            f"{self._settings.SESSION_KEY_PREFIX}:oidc:{key}",
            json.dumps(payload),
            ex=ttl,
        )

    async def consume_ephemeral_state(self, key: str) -> dict[str, Any] | None:
        """Atomically fetch and delete short-lived OIDC state payload."""
        full_key = f"{self._settings.SESSION_KEY_PREFIX}:oidc:{key}"
        raw = await self._redis.getdel(full_key)
        if not raw:
            return None
        return json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)


def set_session_cookies(
    response: Response,
    session: SessionData,
    settings: Settings | None = None,
) -> None:
    """Attach HttpOnly `meet_sessionid` and readable `csrftoken` cookies."""
    cfg = settings or get_settings()
    response.set_cookie(
        key=cfg.SESSION_COOKIE_NAME,
        value=session.session_id,
        max_age=cfg.SESSION_COOKIE_AGE,
        httponly=cfg.SESSION_COOKIE_HTTPONLY,
        secure=cfg.SESSION_COOKIE_SECURE,
        samesite=cfg.SESSION_COOKIE_SAMESITE,
        domain=cfg.SESSION_COOKIE_DOMAIN,
        path="/",
    )
    response.set_cookie(
        key=cfg.CSRF_COOKIE_NAME,
        value=session.csrf_token,
        max_age=cfg.SESSION_COOKIE_AGE,
        httponly=False,  # Readable by frontend fetchApi for X-CSRFToken header
        secure=cfg.CSRF_COOKIE_SECURE,
        samesite=cfg.CSRF_COOKIE_SAMESITE,
        domain=cfg.SESSION_COOKIE_DOMAIN,
        path="/",
    )


def clear_session_cookies(response: Response, settings: Settings | None = None) -> None:
    """Expire session and CSRF cookies."""
    cfg = settings or get_settings()
    response.delete_cookie(cfg.SESSION_COOKIE_NAME, path="/", domain=cfg.SESSION_COOKIE_DOMAIN)
    response.delete_cookie(cfg.CSRF_COOKIE_NAME, path="/", domain=cfg.SESSION_COOKIE_DOMAIN)
