"""Core `/users/` endpoints: `me/`, list, preference update, and transit code exchange."""

import json
from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db, get_redis, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.security import create_access_token
from app.models.core import Application, ApplicationScope, User
from app.schemas.common import PaginatedResponse
from app.schemas.core import AccessTokenOut, TransitCodeIn, UserOut, UserPatchIn

router = APIRouter(prefix="/users", tags=["core-users"])


@router.get("/me/", response_model=UserOut)
async def get_me(user: User = Depends(get_current_user)) -> UserOut:
    """Return currently authenticated user profile."""
    return UserOut.model_validate(user)


@router.get("/", response_model=PaginatedResponse[UserOut])
async def list_users(
    q: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PaginatedResponse[UserOut]:
    """List users (gated behind `ALLOW_UNSECURE_USER_LISTING`)."""
    if not settings.ALLOW_UNSECURE_USER_LISTING:
        return PaginatedResponse(count=0, next=None, previous=None, results=[])

    stmt = select(User)
    count_stmt = select(func.count(User.id))
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(User.email.ilike(pattern))
        count_stmt = count_stmt.where(User.email.ilike(pattern))

    total = int((await db.execute(count_stmt)).scalar_one())
    offset = (page - 1) * page_size
    rows = (
        await db.execute(stmt.order_by(User.created_at.desc()).offset(offset).limit(page_size))
    ).scalars().all()
    return PaginatedResponse(
        count=total,
        next=None,
        previous=None,
        results=[UserOut.model_validate(row) for row in rows],
    )


@router.patch("/{user_id}/", response_model=UserOut, dependencies=[Depends(verify_csrf)])
async def patch_user(
    user_id: UUID,
    payload: UserPatchIn,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserOut:
    """Update the authenticated user's own preferences."""
    if current_user.id != user_id:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="You can only update your own user profile.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    update_data = payload.model_dump(exclude_unset=True)
    if (
        "default_room_encryption_mode" in update_data
        and update_data["default_room_encryption_mode"] != "none"
        and not settings.ENCRYPTION_ENABLED
    ):
        raise HoproAPIException(
            code="VALIDATION_ERROR",
            message="Encryption is not enabled on this server.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if "default_room_configuration" in update_data and hasattr(
        update_data["default_room_configuration"], "model_dump"
    ):
        update_data["default_room_configuration"] = update_data[
            "default_room_configuration"
        ].model_dump(exclude_none=True)

    for key, value in update_data.items():
        setattr(current_user, key, value)

    await db.commit()
    await db.refresh(current_user)
    return UserOut.model_validate(current_user)


@router.post("/exchange-access-token/", response_model=AccessTokenOut)
async def exchange_access_token(
    payload: TransitCodeIn,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> AccessTokenOut:
    """Exchange a single-use embedded transit code for a short-lived User Access JWT."""
    if not settings.USER_ACCESS_TOKEN_ENABLED or not settings.USER_ACCESS_TOKEN_SECRET_KEY:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="User access token exchange is disabled.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    raw = await redis.getdel(f"transit_code:{payload.code}")
    if not raw:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Invalid, expired or already used transit code.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    code_data = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    client_id = code_data.get("client_id")
    user_id = code_data.get("user_id")

    user = (
        await db.execute(
            select(User).where(User.id == UUID(str(user_id)), User.is_active.is_(True))
        )
    ).scalar_one_or_none()
    if user is None:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="This account can no longer access the application.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    app_exists = (
        await db.execute(
            select(Application.id).where(
                Application.client_id == client_id,
                Application.is_active.is_(True),
                Application.scopes.contains([ApplicationScope.USERS_SESSION.value]),
            )
        )
    ).scalar_one_or_none()
    if app_exists is None:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="This application can no longer create user sessions.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    token = create_access_token(
        user.id,
        secret_key=settings.USER_ACCESS_TOKEN_SECRET_KEY,
        algorithm=settings.USER_ACCESS_TOKEN_ALG,
        expires_delta=timedelta(seconds=settings.USER_ACCESS_TOKEN_TTL),
        issuer=settings.USER_ACCESS_TOKEN_ISSUER,
        audience=settings.USER_ACCESS_TOKEN_AUDIENCE,
        extra_claims={
            "scope": "user:access",
            "client_id": client_id or "unknown",
            "token_type": settings.USER_ACCESS_TOKEN_TYPE_CLAIM,
        },
    )
    return AccessTokenOut(
        access_token=token,
        token_type=settings.USER_ACCESS_TOKEN_TYPE,
        expires_in=settings.USER_ACCESS_TOKEN_TTL,
        scope="user:access",
    )
