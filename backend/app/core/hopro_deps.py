"""Shared HopRo FastAPI dependencies: profile lookup, password gate, RBAC & meeting access."""

from uuid import UUID

from fastapi import Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.deps import get_current_user, get_db, get_optional_user
from app.core.exceptions import HoproAPIException
from app.models.core import Room, User
from app.models.hopro import HoproMeeting, HoproRole, HoproUserProfile, MeetingParticipant
from app.services.livekit import generate_livekit_token

_PASSWORD_CHANGE_EXEMPT = (
    "/api/v1.0/hopro/auth/login/",
    "/api/v1.0/hopro/auth/change-password/",
    "/api/v1.0/hopro/auth/logout/",
    "/api/v1.0/hopro/auth/me/",
    "/api/v1.0/hopro/internal/",
)


async def get_or_create_profile(db: AsyncSession, user: User) -> HoproUserProfile:
    """Fetch user's `HoproUserProfile`, creating a default participant profile if absent."""
    profile = getattr(user, "hopro_profile", None)
    if profile is not None:
        return profile
    stmt = select(HoproUserProfile).where(HoproUserProfile.user_id == user.id)
    profile = (await db.execute(stmt)).scalar_one_or_none()
    if profile is None:
        profile = HoproUserProfile(user_id=user.id)
        db.add(profile)
        await db.flush()
    return profile


async def get_hopro_user(
    request: Request,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Require authenticated user and enforce `must_change_password` gate on HopRo routes."""
    profile = await get_or_create_profile(db, user)
    user.hopro_profile = profile
    if profile.must_change_password and not request.url.path.startswith(_PASSWORD_CHANGE_EXEMPT):
        raise HoproAPIException(
            code="PASSWORD_CHANGE_REQUIRED",
            message="You must change your temporary password before accessing this resource.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


async def get_optional_hopro_user(
    user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    if user is None:
        return None
    user.hopro_profile = await get_or_create_profile(db, user)
    return user


async def require_hopro_admin(user: User = Depends(get_hopro_user)) -> User:
    """Allow only users with `HoproRole.ADMIN`."""
    profile = user.hopro_profile
    if profile is None or profile.role != HoproRole.ADMIN.value:
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Admin role is required.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


async def require_meeting_creator(user: User = Depends(get_hopro_user)) -> User:
    """Allow Secretary or Chair users to create HopRo meetings."""
    profile = user.hopro_profile
    if profile is None or profile.role not in (HoproRole.SECRETARY.value, HoproRole.CHAIR.value):
        raise HoproAPIException(
            code="FORBIDDEN",
            message="Only Secretary or Chair accounts can perform this action.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


async def resolve_meeting_by_ref(
    db: AsyncSession,
    meeting_ref: str,
    *,
    with_details: bool = False,
) -> HoproMeeting:
    """Resolve `HoproMeeting` by UUID primary key or `meet_room.slug`."""
    ref = str(meeting_ref).strip()
    stmt = select(HoproMeeting).options(selectinload(HoproMeeting.room))
    if with_details:
        stmt = stmt.options(
            selectinload(HoproMeeting.participants),
            selectinload(HoproMeeting.documents),
            selectinload(HoproMeeting.term_overrides),
            selectinload(HoproMeeting.conclusions),
            selectinload(HoproMeeting.minutes),
        )
    try:
        parsed = UUID(ref)
        stmt = stmt.where(HoproMeeting.id == parsed)
    except ValueError:
        stmt = stmt.join(Room, HoproMeeting.room_id == Room.resource_id).where(
            Room.slug == ref.lower()
        )
    meeting = (await db.execute(stmt)).scalar_one_or_none()
    if meeting is None:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Meeting not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return meeting


async def check_meeting_content_access(
    db: AsyncSession, user: User, meeting: HoproMeeting
) -> None:
    """Verify explicit membership or raise 403 ADMIN_CONTENT_ISOLATION / FORBIDDEN."""
    if user.id in (meeting.chair_id, meeting.secretary_id):
        return

    is_member = (
        await db.execute(
            select(MeetingParticipant.id).where(
                MeetingParticipant.meeting_id == meeting.id,
                MeetingParticipant.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if is_member is not None:
        return

    profile = await get_or_create_profile(db, user)
    if profile.role == HoproRole.ADMIN.value:
        raise HoproAPIException(
            code="ADMIN_CONTENT_ISOLATION",
            message="Admin accounts cannot access meeting content without explicit invitation.",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    raise HoproAPIException(
        code="FORBIDDEN",
        message="You do not have access to this meeting.",
        status_code=status.HTTP_403_FORBIDDEN,
    )


def build_hopro_livekit_credentials(
    meeting: HoproMeeting,
    user: User,
    settings: Settings | None = None,
) -> dict[str, str]:
    """Generate LiveKit credentials for a HopRo meeting participant."""
    cfg = settings or get_settings()
    room_name = str(meeting.room_id)
    role = "owner" if user.id in (meeting.chair_id, meeting.secretary_id) else "member"
    token = generate_livekit_token(
        room=room_name,
        user=user,
        role=role,
        settings=cfg,
    )
    return {"url": cfg.LIVEKIT_API_URL, "room": room_name, "token": token}
