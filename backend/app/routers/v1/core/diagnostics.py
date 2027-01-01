"""Core `/diagnostics/` endpoints."""

from datetime import timedelta
from uuid import uuid4

from fastapi import APIRouter, Depends, status

from app.core.config import Settings, get_settings
from app.core.deps import get_optional_user
from app.core.exceptions import HoproAPIException
from app.models.core import User
from app.schemas.core import DiagnosticsConnectionOut, LiveKitConnectionOut
from app.services.livekit import generate_livekit_token

router = APIRouter(prefix="/diagnostics", tags=["core-diagnostics"])


@router.get("/")
async def diagnostics_status(settings: Settings = Depends(get_settings)) -> dict[str, bool]:
    """Return diagnostics capability status."""
    return {"connection_test_enabled": settings.CONNECTION_TEST_ENABLED}


@router.post("/connection/", response_model=DiagnosticsConnectionOut)
async def connection_test(
    user: User | None = Depends(get_optional_user),
    settings: Settings = Depends(get_settings),
) -> DiagnosticsConnectionOut:
    """Issue a short-lived LiveKit token for an ephemeral connection-test room."""
    if not settings.CONNECTION_TEST_ENABLED:
        raise HoproAPIException(
            code="NOT_FOUND",
            message="Connection diagnostics are disabled.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    room_name = f"{settings.CONNECTION_TEST_ROOM_PREFIX}-{uuid4()}"
    expires_in = settings.CONNECTION_TEST_TOKEN_TTL_SECONDS
    token = generate_livekit_token(
        room=room_name,
        user=user,
        username="Connection Test",
        ttl=timedelta(seconds=expires_in),
        settings=settings,
    )
    return DiagnosticsConnectionOut(
        livekit=LiveKitConnectionOut(
            url=settings.LIVEKIT_API_URL,
            room=room_name,
            token=token,
            expires_in=expires_in,
        )
    )
