"""Application settings powered by pydantic-settings."""

from functools import lru_cache
from typing import Any, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized configuration for the GreenNova FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    APP_TITLE: str = "GreenNova Meet & HopRo API"
    APP_VERSION: str = "1.0.0"
    API_VERSION: str = "v1.0"
    LANGUAGE_CODE: str = "en-us"
    TIME_ZONE: str = "UTC"
    LOG_LEVEL: str = "INFO"

    # Database (SQLAlchemy 2.0 + psycopg v3 async/sync)
    DATABASE_URL: str = "postgresql+psycopg://meet:meet@postgresql:5432/meet"
    DATABASE_ECHO: bool = False
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20

    # Redis & Celery
    REDIS_URL: str = "redis://redis:6379/0"
    SESSION_REDIS_URL: str | None = None
    CELERY_BROKER_URL: str = "redis://redis:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://redis:6379/1"
    CELERY_ENABLED: bool = False

    # Security, Sessions & CSRF
    SECRET_KEY: str = "dev-insecure-change-me-in-production-min-32-bytes"  # noqa: S105
    SESSION_COOKIE_NAME: str = "meet_sessionid"
    SESSION_COOKIE_AGE: int = 60 * 60 * 12  # 12 hours
    SESSION_COOKIE_SECURE: bool = False
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    SESSION_COOKIE_DOMAIN: str | None = None
    SESSION_KEY_PREFIX: str = "meet:session"

    CSRF_COOKIE_NAME: str = "csrftoken"
    CSRF_HEADER_NAME: str = "X-CSRFToken"
    CSRF_COOKIE_SECURE: bool = False
    CSRF_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"
    CSRF_TRUSTED_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:8071",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:8071",
        ]
    )
    CORS_ALLOWED_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:8071",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:8071",
        ]
    )

    # Embedded User Access JWT & HopRo JWT
    USER_ACCESS_TOKEN_ENABLED: bool = False
    USER_ACCESS_TOKEN_SECRET_KEY: str = ""
    USER_ACCESS_TOKEN_ALG: str = "HS256"  # noqa: S105
    USER_ACCESS_TOKEN_ISSUER: str = "meet"  # noqa: S105
    USER_ACCESS_TOKEN_AUDIENCE: str = "meet-api"  # noqa: S105
    USER_ACCESS_TOKEN_TTL: int = 3600
    USER_ACCESS_TOKEN_TYPE: str = "Bearer"  # noqa: S105
    USER_ACCESS_TOKEN_TYPE_CLAIM: str = "user_access"  # noqa: S105
    TRANSIT_CODE_NBYTES: int = 32

    HOPRO_JWT_ALG: str = "HS256"
    HOPRO_JWT_TTL_SECONDS: int = 60 * 60 * 12

    # Keycloak OIDC (optional, gated behind OIDC_ENABLED)
    OIDC_ENABLED: bool = False
    OIDC_CREATE_USER: bool = True
    OIDC_VERIFY_SSL: bool = True
    OIDC_TIMEOUT: int = 5
    OIDC_RP_SIGN_ALGO: str = "RS256"
    OIDC_RP_CLIENT_ID: str = "meet"
    OIDC_RP_CLIENT_SECRET: str | None = None
    OIDC_OP_AUTHORIZATION_ENDPOINT: str | None = None
    OIDC_OP_TOKEN_ENDPOINT: str | None = None
    OIDC_OP_USER_ENDPOINT: str | None = None
    OIDC_OP_JWKS_ENDPOINT: str | None = None
    OIDC_OP_LOGOUT_ENDPOINT: str | None = None
    OIDC_RP_SCOPES: str = "openid email profile"
    OIDC_USE_PKCE: bool = True
    OIDC_PKCE_CODE_CHALLENGE_METHOD: str = "S256"
    OIDC_USE_NONCE: bool = True
    OIDC_REDIRECT_FIELD_NAME: str = "returnTo"
    OIDC_USERINFO_FULLNAME_FIELDS: list[str] = Field(
        default_factory=lambda: ["given_name", "family_name"]
    )
    OIDC_USERINFO_SHORTNAME_FIELD: str = "given_name"
    LOGIN_REDIRECT_URL: str = "/"
    LOGIN_REDIRECT_URL_FAILURE: str = "/?auth_error=1"
    LOGOUT_REDIRECT_URL: str = "/"

    # HopRo AI & Internal Gateway
    HOPRO_AI_MODE: Literal["mock", "live"] = "mock"
    HOPRO_INTERNAL_API_TOKEN: str = ""
    HOPRO_LLM_ENDPOINT: str | None = None
    HOPRO_ASR_ENDPOINT: str | None = None
    HOPRO_ENROLLMENT_ENDPOINT: str | None = None

    # S3 / Garage Object Storage
    AWS_S3_ENDPOINT_URL: str | None = "http://localhost:3900"
    AWS_S3_ACCESS_KEY_ID: str = ""
    AWS_S3_SECRET_ACCESS_KEY: str = ""
    AWS_S3_REGION_NAME: str = "garage"
    AWS_STORAGE_BUCKET_NAME: str = "meet-media-storage"
    AWS_S3_SIGNATURE_VERSION: str = "s3v4"
    AWS_S3_UPLOAD_POLICY_EXPIRATION: int = 60
    AWS_S3_DOMAIN_REPLACE: str | None = None
    MEDIA_BASE_URL: str = ""
    MEDIA_URL: str = "/media/"
    MEDIA_AUTH_ORIGINAL_URL_HEADER: str = "x-original-url"

    # LiveKit
    LIVEKIT_API_KEY: str = "devkey"
    LIVEKIT_API_SECRET: str = "devsecret"  # noqa: S105
    LIVEKIT_API_URL: str = "ws://localhost:7880"
    LIVEKIT_INTERNAL_URL: str = ""
    LIVEKIT_VERIFY_SSL: bool = True
    LIVEKIT_API_TIMEOUT_SECONDS: int = 10
    LIVEKIT_FORCE_WSS_PROTOCOL: bool = False
    LIVEKIT_ENABLE_FIREFOX_PROXY_WORKAROUND: bool = False
    LIVEKIT_DEFAULT_SOURCES: list[str] = Field(
        default_factory=lambda: [
            "camera",
            "microphone",
            "screen_share",
            "screen_share_audio",
        ]
    )
    LIVEKIT_DEFAULT_VIDEO_CODEC: str = "vp9"
    LIVEKIT_RECONNECT_BACKOFF_ENABLED: bool = True
    LIVEKIT_RECONNECT_BASE_DELAY_MS: int = 1000
    LIVEKIT_RECONNECT_MAX_DELAY_MS: int = 10000
    LIVEKIT_RECONNECT_GIVE_UP_AFTER_MS: int = 180000
    LIVEKIT_RECONNECT_BACKOFF_RESET_MS: int = 120000
    LIVEKIT_WEBHOOK_EVENTS_FILTER_REGEX: str | None = None

    # Core Meet Behavior & Feature Flags
    ALLOW_UNREGISTERED_ROOMS: bool = True
    ALLOW_UNSECURE_USER_LISTING: bool = False
    AUTHENTICATED_PARTICIPANTS_CAN_EDIT_DISPLAY_NAME: bool = True
    ENCRYPTION_ENABLED: bool = False
    RESOURCE_DEFAULT_ACCESS_LEVEL: str = "public"
    ROOM_SUBTITLE_ENABLED: bool = False
    PARTICIPANT_FORBIDDEN_PERMISSION_FIELDS: list[str] = Field(
        default_factory=lambda: ["hidden", "recorder", "agent"]
    )
    CONNECTION_TEST_ENABLED: bool = True
    CONNECTION_TEST_TOKEN_TTL_SECONDS: int = 300
    CONNECTION_TEST_ROOM_EXTRA_AGE_SECONDS: int = 10
    CONNECTION_TEST_ROOM_PREFIX: str = "connection-test"

    # Recording
    RECORDING_ENABLE: bool = False
    RECORDING_AUTHENTICATED_PARTICIPANTS_ENABLED: bool = True
    RECORDING_OUTPUT_FOLDER: str = "recordings"
    RECORDING_EXPIRATION_DAYS: int | None = None
    RECORDING_MAX_DURATION: int | None = None
    RECORDING_CUSTOM_ENCODING_ENABLED: bool = False
    RECORDING_ENCODING_AVAILABLE_RESOLUTIONS: dict[str, dict[str, int]] = Field(
        default_factory=lambda: {
            "540p": {"width": 960, "height": 540},
            "720p": {"width": 1280, "height": 720},
            "1080p": {"width": 1920, "height": 1080},
        }
    )
    RECORDING_ENCODING_AVAILABLE_PROFILES: dict[str, dict[str, Any]] = Field(
        default_factory=lambda: {
            "talking_heads": {
                "fps": 15,
                "kbps": {"540p": 400, "720p": 700, "1080p": 1200},
            },
            "text": {
                "fps": 15,
                "kbps": {"540p": 600, "720p": 1000, "1080p": 1800},
            },
            "mixed": {
                "fps": 20,
                "kbps": {"540p": 900, "720p": 1500, "1080p": 2500},
            },
        }
    )
    RECORDING_ENCODING_DEFAULT_PROFILE: str = "mixed"
    RECORDING_ENCODING_DEFAULT_RESOLUTION: str = "720p"

    # File Upload
    FILE_UPLOAD_ENABLED: bool = True
    FILE_UPLOAD_PATH: str = "files"
    FILE_UPLOAD_TMP_PATH: str = "tmp/files"
    FILE_UPLOAD_APPLY_RESTRICTIONS: bool = True
    FILE_UPLOAD_RESTRICTIONS: dict[str, dict[str, Any]] = Field(
        default_factory=lambda: {
            "background_image": {
                "max_count_by_user": 12,
                "max_size": 10 * 1024 * 1024,
                "allowed_extensions": [".jpg", ".jpeg", ".png", ".webp"],
                "allowed_mimetypes": ["image/jpeg", "image/png", "image/webp"],
            }
        }
    )

    # Telephony
    ROOM_TELEPHONY_ENABLED: bool = False
    ROOMKIT_ENABLED: bool = False
    ROOM_TELEPHONY_PHONE_NUMBER: str | None = None
    ROOM_TELEPHONY_DEFAULT_COUNTRY: str | None = None
    ROOM_TELEPHONY_PIN_LENGTH: int = 10
    ROOM_TELEPHONY_PIN_MAX_RETRIES: int = 10

    # Lobby
    LOBBY_KEY_PREFIX: str = "lobby"
    LOBBY_WAITING_TIMEOUT: int = 30
    LOBBY_ACCEPTED_TIMEOUT: int = 3600
    LOBBY_DENIED_TIMEOUT: int = 15
    LOBBY_NOTIFICATION_TYPE: str = "participantWaiting"

    # Frontend extra overrides
    FRONTEND_CONFIGURATION: dict[str, Any] = Field(default_factory=dict)

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        """Ensure PostgreSQL URLs use psycopg v3 driver for SQLAlchemy 2.0 async/sync."""
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return "postgresql+psycopg://" + value[len("postgres://") :]
            if value.startswith("postgresql://"):
                return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @property
    def effective_session_redis_url(self) -> str:
        """Return Redis URL used by the session store."""
        return self.SESSION_REDIS_URL or self.REDIS_URL

    @property
    def api_prefix(self) -> str:
        """Return versioned API prefix, e.g. /api/v1.0."""
        return f"/api/{self.API_VERSION}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
