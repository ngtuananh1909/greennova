"""GET /api/v1.0/config/ endpoint returning frontend runtime configuration."""

from typing import Any

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter(tags=["core-config"])


@router.get("/config/")
async def get_frontend_configuration(
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Return frontend configuration dict matching legacy `core.api.get_frontend_configuration`."""
    bg_cfg = settings.FILE_UPLOAD_RESTRICTIONS.get("background_image", {})
    payload: dict[str, Any] = {
        "LANGUAGE_CODE": settings.LANGUAGE_CODE,
        "is_silent_login_enabled": settings.OIDC_ENABLED,
        "recording": {
            "is_enabled": settings.RECORDING_ENABLE,
            "available_modes": ["screen_recording", "transcript"],
            "expiration_days": settings.RECORDING_EXPIRATION_DAYS,
            "max_duration": settings.RECORDING_MAX_DURATION,
            "encoding": {
                "is_custom_enabled": settings.RECORDING_CUSTOM_ENCODING_ENABLED,
                "available_resolutions": list(
                    settings.RECORDING_ENCODING_AVAILABLE_RESOLUTIONS.keys()
                ),
                "available_profiles": list(
                    settings.RECORDING_ENCODING_AVAILABLE_PROFILES.keys()
                ),
                "default_resolution": settings.RECORDING_ENCODING_DEFAULT_RESOLUTION,
                "default_profile": settings.RECORDING_ENCODING_DEFAULT_PROFILE,
            },
            "authenticated_participants_enabled": (
                settings.RECORDING_AUTHENTICATED_PARTICIPANTS_ENABLED
            ),
        },
        "background_image": {
            "upload_is_enabled": settings.FILE_UPLOAD_ENABLED,
            "max_count_by_user": bg_cfg.get("max_count_by_user", 12),
            "max_size": bg_cfg.get("max_size", 10 * 1024 * 1024),
            "allowed_extensions": bg_cfg.get(
                "allowed_extensions", [".jpg", ".jpeg", ".png", ".webp"]
            ),
            "allowed_mimetypes": bg_cfg.get(
                "allowed_mimetypes", ["image/jpeg", "image/png", "image/webp"]
            ),
        },
        "telephony": (
            {
                "enabled": True,
                "default_country": settings.ROOM_TELEPHONY_DEFAULT_COUNTRY,
                "international_phone_number": settings.ROOM_TELEPHONY_PHONE_NUMBER,
            }
            if settings.ROOM_TELEPHONY_ENABLED and settings.ROOM_TELEPHONY_PHONE_NUMBER
            else {"enabled": False}
        ),
        "resource": {
            "default_access_level": settings.RESOURCE_DEFAULT_ACCESS_LEVEL,
        },
        "subtitle": {"enabled": settings.ROOM_SUBTITLE_ENABLED},
        "diagnostics": {"connection_test_enabled": settings.CONNECTION_TEST_ENABLED},
        "livekit": {
            "url": settings.LIVEKIT_API_URL,
            "force_wss_protocol": settings.LIVEKIT_FORCE_WSS_PROTOCOL,
            "enable_firefox_proxy_workaround": settings.LIVEKIT_ENABLE_FIREFOX_PROXY_WORKAROUND,
            "default_sources": list(settings.LIVEKIT_DEFAULT_SOURCES),
            "default_video_codec": settings.LIVEKIT_DEFAULT_VIDEO_CODEC,
            "reconnect": {
                "backoff_enabled": settings.LIVEKIT_RECONNECT_BACKOFF_ENABLED,
                "base_delay_ms": settings.LIVEKIT_RECONNECT_BASE_DELAY_MS,
                "max_delay_ms": settings.LIVEKIT_RECONNECT_MAX_DELAY_MS,
                "give_up_after_ms": settings.LIVEKIT_RECONNECT_GIVE_UP_AFTER_MS,
                "backoff_reset_ms": settings.LIVEKIT_RECONNECT_BACKOFF_RESET_MS,
            },
        },
        "allow_unregistered_rooms": settings.ALLOW_UNREGISTERED_ROOMS,
        "authenticated_users_can_edit_display_name": (
            settings.AUTHENTICATED_PARTICIPANTS_CAN_EDIT_DISPLAY_NAME
        ),
        "encryption": {"is_enabled": settings.ENCRYPTION_ENABLED},
    }
    if settings.FRONTEND_CONFIGURATION:
        payload.update(settings.FRONTEND_CONFIGURATION)
    return payload
