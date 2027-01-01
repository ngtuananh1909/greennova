"""Pydantic v2 schemas for Core Meet endpoints."""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

TrackSource = Literal["camera", "microphone", "screen_share", "screen_share_audio"]

DISPLAY_NAME_MAX_BYTES = 255


def _validate_utf8_bytes(value: str | None) -> str | None:
    if value is not None and len(value.encode("utf-8")) > DISPLAY_NAME_MAX_BYTES:
        raise ValueError(f"Must be at most {DISPLAY_NAME_MAX_BYTES} UTF-8 bytes.")
    return value


class RoomConfigurationSchema(BaseModel):
    """Schema for room configuration JSONB."""

    model_config = ConfigDict(extra="forbid")

    can_publish_sources: list[TrackSource] | None = None
    everyone_can_mute: bool | None = None


class UserOut(BaseModel):
    """Public user DTO matching Django `UserSerializer`."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str | None = None
    full_name: str | None = None
    short_name: str | None = None
    timezone: str
    language: str
    default_room_access_level: str | None = None
    default_room_configuration: dict[str, Any] = Field(default_factory=dict)
    default_room_encryption_mode: str = "none"


class UserLightOut(BaseModel):
    """Minimal user representation for nested responses."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str | None = None
    short_name: str | None = None


class UserPatchIn(BaseModel):
    """PATCH `/users/{id}/` payload."""

    timezone: str | None = None
    language: str | None = Field(default=None, max_length=10)
    default_room_access_level: Literal["public", "trusted", "restricted"] | None = None
    default_room_configuration: RoomConfigurationSchema | dict[str, Any] | None = None
    default_room_encryption_mode: Literal["none", "basic"] | None = None


class TransitCodeIn(BaseModel):
    """POST `/users/exchange-access-token/` payload."""

    code: str = Field(min_length=1)


class AccessTokenOut(BaseModel):
    """JWT exchange response."""

    access_token: str
    token_type: str
    expires_in: int
    scope: str = "user:access"


class LiveKitConnectionOut(BaseModel):
    """LiveKit connection credentials returned on room join or diagnostics."""

    url: str
    room: str
    token: str
    expires_in: int | None = None


class ResourceAccessOut(BaseModel):
    """Resource access item nested inside `RoomOut` for admins/owners."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user: UserOut
    resource: UUID
    role: str


class RoomCreateIn(BaseModel):
    """POST `/rooms/` payload."""

    name: str = Field(min_length=1, max_length=500)
    access_level: Literal["public", "trusted", "restricted"] | None = None
    encryption_mode: Literal["none", "basic"] | None = None
    configuration: RoomConfigurationSchema | dict[str, Any] | None = None
    callback_id: str | None = None


class RoomUpdateIn(BaseModel):
    """PUT/PATCH `/rooms/{id}/` payload."""

    name: str | None = Field(default=None, min_length=1, max_length=500)
    access_level: Literal["public", "trusted", "restricted"] | None = None
    encryption_mode: Literal["none", "basic"] | None = None
    configuration: RoomConfigurationSchema | dict[str, Any] | None = None


class RoomOut(BaseModel):
    """Room detail response."""

    id: UUID | None = None
    name: str | None = None
    slug: str | None = None
    configuration: dict[str, Any] = Field(default_factory=dict)
    access_level: str
    pin_code: str | None = None
    encryption_mode: str = "none"
    accesses: list[ResourceAccessOut] | None = None
    livekit: LiveKitConnectionOut | None = None


class RoomListOut(BaseModel):
    """Lightweight room DTO."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str | None = None
    access_level: str


class JoinRoomIn(BaseModel):
    """POST `/rooms/{id}/join/` payload."""

    username: str | None = Field(default=None, max_length=255)

    @field_validator("username")
    @classmethod
    def _check_bytes(cls, value: str | None) -> str | None:
        return _validate_utf8_bytes(value)


class RequestEntryIn(BaseModel):
    """POST `/rooms/{id}/request-entry/` payload."""

    username: str = Field(default="", max_length=255)
    participant_id: str | None = Field(default=None, max_length=255)

    @field_validator("username")
    @classmethod
    def _check_bytes(cls, value: str) -> str:
        _validate_utf8_bytes(value)
        return value


class ParticipantEntryDecisionIn(BaseModel):
    """POST `/rooms/{id}/enter/` payload."""

    participant_id: UUID
    allow_entry: bool


class CreationCallbackIn(BaseModel):
    """POST `/rooms/creation-callback/` payload."""

    callback_id: str = Field(min_length=1)


class RoomInviteIn(BaseModel):
    """POST `/rooms/{id}/invite/` payload."""

    emails: list[EmailStr] = Field(min_length=1)


class MuteParticipantIn(BaseModel):
    """POST `/rooms/{id}/mute-participant/` payload."""

    participant_identity: str = Field(min_length=1)
    track_sid: str = Field(min_length=1, max_length=255)


class ParticipantRoleIn(BaseModel):
    """POST `/rooms/{id}/update-participant-role/` payload."""

    participant_identity: str = Field(min_length=1)
    role: Literal["member", "administrator"]


class ParticipantPermissionIn(BaseModel):
    """LiveKit ParticipantPermission subset."""

    model_config = ConfigDict(extra="forbid")

    can_subscribe: bool | None = None
    can_publish: bool | None = None
    can_publish_data: bool | None = None
    can_publish_sources: list[TrackSource] = Field(default_factory=list)
    hidden: bool | None = None
    recorder: bool | None = None
    can_update_metadata: bool | None = None
    agent: bool | None = None
    can_subscribe_metrics: bool | None = None


class UpdateParticipantIn(BaseModel):
    """POST `/rooms/{id}/update-participant/` payload."""

    participant_identity: str = Field(min_length=1)
    metadata: dict[str, Any] | None = None
    attributes: dict[str, Any] | None = None
    permission: ParticipantPermissionIn | None = None
    name: str | None = Field(default=None, max_length=255)

    @field_validator("name")
    @classmethod
    def _check_bytes(cls, value: str | None) -> str | None:
        return _validate_utf8_bytes(value)


class RemoveParticipantIn(BaseModel):
    """POST `/rooms/{id}/remove-participant/` payload."""

    participant_identity: str = Field(min_length=1)


class RaiseHandIn(BaseModel):
    """POST `/rooms/{id}/toggle-hand/` payload."""

    raised: bool


class ToggleSubtitleIn(BaseModel):
    """POST `/rooms/{id}/toggle-subtitle/` payload."""

    enabled: bool


class RenameParticipantIn(BaseModel):
    """POST `/rooms/{id}/rename/` payload."""

    name: str = Field(min_length=1, max_length=255)

    @field_validator("name")
    @classmethod
    def _check_bytes(cls, value: str) -> str:
        _validate_utf8_bytes(value)
        return value


class StartRecordingIn(BaseModel):
    """POST `/rooms/{id}/start-recording/` payload."""

    mode: Literal["screen_recording", "transcript"]
    options: dict[str, Any] | None = None


class RecordingOut(BaseModel):
    """Recording response matching `RecordingSerializer`."""

    id: UUID
    room: RoomListOut
    created_at: datetime
    updated_at: datetime
    status: str
    mode: str
    options: dict[str, Any] = Field(default_factory=dict)
    key: str
    is_expired: bool = False
    expired_at: datetime | None = None


class ExternalProcessEventIn(BaseModel):
    """POST `/recordings/external-process-hook/` payload."""

    job_id: str = Field(min_length=1)
    type: str | None = None
    status: str | None = None


class FileCreateIn(BaseModel):
    """POST `/files/` payload."""

    id: UUID | None = None
    filename: str = Field(min_length=1, max_length=255)
    type: Literal["background_image"] = "background_image"
    title: str | None = Field(default=None, max_length=255)
    description: str | None = None


class FileUpdateIn(BaseModel):
    """PATCH/PUT `/files/{id}/` payload."""

    title: str | None = Field(default=None, max_length=255)
    description: str | None = None


class FileOut(BaseModel):
    """File response matching `ListFileSerializer` / `CreateFileSerializer`."""

    id: UUID
    created_at: datetime
    updated_at: datetime
    title: str
    type: str
    creator: UserLightOut | None = None
    deleted_at: datetime | None = None
    hard_deleted_at: datetime | None = None
    filename: str
    upload_state: str
    mimetype: str | None = None
    size: int | None = None
    description: str | None = None
    url: str | None = None
    abilities: dict[str, bool] = Field(default_factory=dict)
    policy: str | None = None


class DiagnosticsConnectionOut(BaseModel):
    """POST `/diagnostics/connection/` response."""

    livekit: LiveKitConnectionOut
