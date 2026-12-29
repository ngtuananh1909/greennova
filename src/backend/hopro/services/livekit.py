"""LiveKit token integration wrapper reusing suitenumerique/meet core utilities."""

from django.conf import settings
from rest_framework import status

from core import utils as core_utils

from hopro.exceptions import HoproAPIException


def build_hopro_livekit_credentials(meeting, user) -> dict:
    """Generate LiveKit credentials for a consented HopRo meeting participant."""
    display_name = user.full_name or str(user)
    role = meeting.room.get_role(user)
    try:
        return core_utils.generate_livekit_config(
            room_id=str(meeting.room.id),
            user=user,
            username=display_name,
            configuration=meeting.room.configuration,
            role=role,
            encryption_mode=meeting.room.encryption_mode,
        )
    except Exception as exc:  # noqa: BLE001
        # Allow synthetic fallback strictly in DEBUG or Test mode; fail closed in production.
        if settings.DEBUG or getattr(settings, "HOPRO_TEST_MODE", False):
            livekit_cfg = getattr(settings, "LIVEKIT_CONFIGURATION", {}) or {}
            return {
                "url": livekit_cfg.get("url") or "ws://localhost:7880",
                "room": str(meeting.room.id),
                "token": f"hopro-dev-token-{meeting.room.id}-{user.id}",
            }
        raise HoproAPIException(
            code="LIVEKIT_UNAVAILABLE",
            message="Không thể khởi tạo kết nối LiveKit.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
