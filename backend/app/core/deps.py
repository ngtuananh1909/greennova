"""FastAPI dependencies for DB sessions, authentication, RBAC, CSRF, and internal tokens."""

from collections.abc import AsyncGenerator, Callable, Coroutine
from typing import Any
from uuid import UUID

from fastapi import Depends, Header, Request, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.exceptions import HoproAPIException
from app.core.security import (
    JWTError,
    decode_access_token,
    verify_csrf_token,
    verify_internal_token,
)
from app.core.sessions import RedisSessionStore
from app.db.session import get_db_session
from app.models.core import Application, ApplicationScope, User
from app.models.hopro import HoproRole

SAFE_HTTP_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Yield an async SQLAlchemy session."""
    async for session in get_db_session():
        yield session


async def get_redis(request: Request) -> Redis:
    """Return shared async Redis client from app state."""
    redis_client = getattr(request.app.state, "redis", None)
    if redis_client is None:
        settings = get_settings()
        redis_client = Redis.from_url(settings.effective_session_redis_url, decode_responses=False)
        request.app.state.redis = redis_client
    return redis_client


async def _load_user_by_id(db: AsyncSession, user_id: str) -> User | None:
    try:
        parsed_id = UUID(str(user_id))
    except ValueError:
        return None
    stmt = (
        select(User)
        .options(selectinload(User.hopro_profile))
        .where(User.id == parsed_id, User.is_active.is_(True))
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def _authenticate_bearer(
    token: str,
    db: AsyncSession,
    settings: Settings,
) -> tuple[User | None, str | None]:
    """Try decoding Bearer JWT using USER_ACCESS_TOKEN_SECRET_KEY or SECRET_KEY."""
    if settings.USER_ACCESS_TOKEN_ENABLED and settings.USER_ACCESS_TOKEN_SECRET_KEY:
        try:
            payload = decode_access_token(
                token,
                secret_key=settings.USER_ACCESS_TOKEN_SECRET_KEY,
                algorithms=[settings.USER_ACCESS_TOKEN_ALG],
                issuer=settings.USER_ACCESS_TOKEN_ISSUER,
                audience=settings.USER_ACCESS_TOKEN_AUDIENCE,
            )
            if payload.get("token_type") != settings.USER_ACCESS_TOKEN_TYPE_CLAIM:
                raise HoproAPIException(
                    code="UNAUTHENTICATED",
                    message="Invalid token type.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            client_id = payload.get("client_id")
            if not client_id:
                raise HoproAPIException(
                    code="UNAUTHENTICATED",
                    message="Invalid token claims.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            app_stmt = select(Application.id).where(
                Application.client_id == client_id,
                Application.is_active.is_(True),
                Application.scopes.contains([ApplicationScope.USERS_SESSION.value]),
            )
            if (await db.execute(app_stmt)).scalar_one_or_none() is None:
                raise HoproAPIException(
                    code="UNAUTHENTICATED",
                    message="Application access revoked.",
                    status_code=status.HTTP_401_UNAUTHORIZED,
                )
            user_id = payload.get("user_id") or payload.get("sub")
            if user_id:
                return await _load_user_by_id(db, str(user_id)), "bearer"
        except JWTError:
            pass

    try:
        payload = decode_access_token(
            token,
            secret_key=settings.SECRET_KEY,
            algorithms=[settings.HOPRO_JWT_ALG],
        )
        user_id = payload.get("user_id") or payload.get("sub")
        if user_id:
            return await _load_user_by_id(db, str(user_id)), "bearer"
    except JWTError:
        return None, None

    return None, None


async def get_optional_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> User | None:
    """Resolve authenticated User from Bearer JWT or `meet_sessionid` cookie, or None."""
    request.state.auth_method = None
    request.state.session_data = None

    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            user, auth_method = await _authenticate_bearer(token, db, settings)
            if user is not None:
                request.state.auth_method = auth_method
                return user

    session_id = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if session_id:
        store = RedisSessionStore(redis, settings)
        session_data = await store.get_session(session_id)
        if session_data is not None:
            user = await _load_user_by_id(db, session_data.user_id)
            if user is not None:
                request.state.auth_method = "session"
                request.state.session_data = session_data
                return user

    return None


async def get_current_user(
    user: User | None = Depends(get_optional_user),
) -> User:
    """Require an authenticated active user; return 401 with Session challenge otherwise."""
    if user is None:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
            headers={"WWW-Authenticate": "Session"},
        )
    return user


def require_role(
    *allowed_roles: HoproRole | str,
) -> Callable[..., Coroutine[Any, Any, User]]:
    """Dependency factory enforcing HopRo role membership."""
    normalized = {r.value if isinstance(r, HoproRole) else str(r) for r in allowed_roles}

    async def _checker(user: User = Depends(get_current_user)) -> User:
        profile = getattr(user, "hopro_profile", None)
        user_role = profile.role if profile is not None else HoproRole.PARTICIPANT.value
        if user_role not in normalized:
            raise HoproAPIException(
                code="FORBIDDEN",
                message="You do not have permission to perform this action.",
                status_code=status.HTTP_403_FORBIDDEN,
                details={"required_roles": sorted(normalized)},
            )
        return user

    return _checker


async def verify_csrf(
    request: Request,
    _user: User | None = Depends(get_optional_user),
    settings: Settings = Depends(get_settings),
) -> None:
    """Enforce double-submit CSRF validation for cookie-authenticated unsafe requests."""
    if request.method.upper() in SAFE_HTTP_METHODS:
        return

    auth_method = getattr(request.state, "auth_method", None)
    if auth_method == "bearer":
        return

    session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_cookie:
        return

    cookie_csrf = request.cookies.get(settings.CSRF_COOKIE_NAME)
    header_csrf = request.headers.get(settings.CSRF_HEADER_NAME)
    if not verify_csrf_token(cookie_csrf, header_csrf):
        raise HoproAPIException(
            code="CSRF_FAILED",
            message="CSRF token missing or incorrect.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    session_data = getattr(request.state, "session_data", None)
    if session_data is not None and session_data.csrf_token:
        if not verify_csrf_token(session_data.csrf_token, header_csrf):
            raise HoproAPIException(
                code="CSRF_FAILED",
                message="CSRF token does not match active session.",
                status_code=status.HTTP_403_FORBIDDEN,
            )


async def require_internal_token(
    x_hopro_internal_token: str | None = Header(default=None, alias="X-Hopro-Internal-Token"),
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    """Verify internal worker/agent shared secret using constant-time comparison."""
    expected = settings.HOPRO_INTERNAL_API_TOKEN
    provided = x_hopro_internal_token
    if not provided and authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()

    if not verify_internal_token(provided, expected):
        raise HoproAPIException(
            code="INVALID_INTERNAL_TOKEN",
            message="Invalid or missing internal service token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
