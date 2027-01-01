"""SQLAlchemy 2.0 models mirroring the 9 core Meet PostgreSQL tables."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from os.path import splitext
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    desc,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import (
    Base,
    JSONBType,
    StringArrayType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    UUIDType,
)

if TYPE_CHECKING:
    from app.models.hopro import HoproMeeting, HoproUserProfile


class RoleChoices(StrEnum):
    """Resource/room access role choices."""

    MEMBER = "member"
    ADMIN = "administrator"
    OWNER = "owner"


class RecordingStatusChoices(StrEnum):
    """Lifecycle states for a room recording operation."""

    INITIATED = "initiated"
    ACTIVE = "active"
    STOPPED = "stopped"
    SAVED = "saved"
    ABORTED = "aborted"
    FAILED = "failed"
    FAILED_TO_START = "failed_to_start"
    FAILED_TO_STOP = "failed_to_stop"
    NOTIFICATION_SUCCEEDED = "notification_succeeded"
    EXTERNAL_PROCESS_SUCCESSFUL = "external_process_successful"
    EXTERNAL_PROCESS_FAILED = "external_process_failed"

    @classmethod
    def final_statuses(cls) -> set[str]:
        return {
            cls.STOPPED,
            cls.SAVED,
            cls.ABORTED,
            cls.FAILED,
            cls.EXTERNAL_PROCESS_SUCCESSFUL,
            cls.EXTERNAL_PROCESS_FAILED,
            cls.FAILED_TO_START,
            cls.FAILED_TO_STOP,
        }

    @classmethod
    def saved_statuses(cls) -> set[str]:
        return {
            cls.NOTIFICATION_SUCCEEDED,
            cls.SAVED,
            cls.EXTERNAL_PROCESS_SUCCESSFUL,
            cls.EXTERNAL_PROCESS_FAILED,
        }


class RecordingModeChoices(StrEnum):
    """Recording mode choices."""

    SCREEN_RECORDING = "screen_recording"
    TRANSCRIPT = "transcript"


class RoomAccessLevel(StrEnum):
    """Room access level choices."""

    PUBLIC = "public"
    TRUSTED = "trusted"
    RESTRICTED = "restricted"


class EncryptionMode(StrEnum):
    """Room end-to-end encryption mode choices."""

    NONE = "none"
    BASIC = "basic"


class ApplicationScope(StrEnum):
    """Available permission scopes for external applications."""

    ROOMS_CREATE = "rooms:create"
    ROOMS_LIST = "rooms:list"
    ROOMS_RETRIEVE = "rooms:retrieve"
    ROOMS_UPDATE = "rooms:update"
    ROOMS_DELETE = "rooms:delete"
    USERS_SESSION = "users:session"


class FileUploadStateChoices(StrEnum):
    """Possible upload states of a File."""

    PENDING = "pending"
    ANALYZING = "analyzing"
    READY = "ready"


class FileTypeChoices(StrEnum):
    """Possible types of an uploaded File."""

    BACKGROUND_IMAGE = "background_image"


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Core user table (`meet_user`)."""

    __tablename__ = "meet_user"
    __table_args__ = (
        Index("user_email_idx", "email"),
        Index(
            "unique_email_when_sub_is_null",
            func.lower(text("email")),
            unique=True,
            postgresql_where=text("sub IS NULL"),
        ),
    )

    password: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    last_login: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sub: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    admin_email: Mapped[str | None] = mapped_column(String(254), unique=True, nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    short_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="en-us", nullable=False)
    timezone: Mapped[str] = mapped_column(String(63), default="UTC", nullable=False)
    default_room_access_level: Mapped[str | None] = mapped_column(String(50), nullable=True)
    default_room_configuration: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    default_room_encryption_mode: Mapped[str] = mapped_column(
        String(20), default=EncryptionMode.NONE.value, nullable=False
    )
    is_device: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_staff: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    accesses: Mapped[list[ResourceAccess]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    files_created: Mapped[list[File]] = relationship(back_populates="creator")
    hopro_profile: Mapped[HoproUserProfile | None] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )

    def get_teams(self) -> list[str]:
        """Return team identifiers for this user (hook for future team sync)."""
        return []


class Resource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Base access-controlled resource table (`meet_resource`)."""

    __tablename__ = "meet_resource"

    accesses: Mapped[list[ResourceAccess]] = relationship(
        back_populates="resource", cascade="all, delete-orphan"
    )
    room: Mapped[Room | None] = relationship(
        back_populates="resource", uselist=False, cascade="all, delete-orphan"
    )


class ResourceAccess(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-to-resource role mapping (`meet_resource_access`)."""

    __tablename__ = "meet_resource_access"
    __table_args__ = (
        UniqueConstraint("user_id", "resource_id", name="resource_access_unique_user_resource"),
    )

    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_resource.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(20), default=RoleChoices.MEMBER.value, nullable=False
    )

    resource: Mapped[Resource] = relationship(back_populates="accesses")
    user: Mapped[User] = relationship(back_populates="accesses")


class Room(Base):
    """Meeting room table (`meet_room`), 1:1 parent-linked with `meet_resource`."""

    __tablename__ = "meet_room"

    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_resource.id", ondelete="CASCADE"),
        primary_key=True,
    )
    name: Mapped[str] = mapped_column(String(500), nullable=False)
    slug: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    access_level: Mapped[str] = mapped_column(
        String(50), default=RoomAccessLevel.PUBLIC.value, nullable=False
    )
    encryption_mode: Mapped[str] = mapped_column(
        String(20), default=EncryptionMode.NONE.value, nullable=False
    )
    configuration: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    pin_code: Mapped[str | None] = mapped_column(Text, unique=True, nullable=True)
    last_started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    resource: Mapped[Resource] = relationship(back_populates="room")
    recordings: Mapped[list[Recording]] = relationship(
        back_populates="room", cascade="all, delete-orphan"
    )
    hopro_meeting: Mapped[HoproMeeting | None] = relationship(
        back_populates="room", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def id(self) -> uuid.UUID:
        """Expose `resource_id` as `id` for API compatibility."""
        return self.resource_id

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    @property
    def is_public(self) -> bool:
        return self.access_level == RoomAccessLevel.PUBLIC.value

    @property
    def is_encrypted(self) -> bool:
        return self.encryption_mode != EncryptionMode.NONE.value


class Recording(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Room recording metadata (`meet_recording`)."""

    __tablename__ = "meet_recording"
    __table_args__ = (
        Index(
            "unique_initiated_or_active_recording_per_room",
            "room_id",
            unique=True,
            postgresql_where=text("status IN ('active', 'initiated')"),
        ),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_room.resource_id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(50), default=RecordingStatusChoices.INITIATED.value, nullable=False
    )
    worker_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mode: Mapped[str] = mapped_column(
        String(20), default=RecordingModeChoices.SCREEN_RECORDING.value, nullable=False
    )
    options: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    external_process_id: Mapped[str | None] = mapped_column(
        String(255), unique=True, nullable=True
    )

    room: Mapped[Room] = relationship(back_populates="recordings")
    accesses: Mapped[list[RecordingAccess]] = relationship(
        back_populates="recording", cascade="all, delete-orphan"
    )

    @property
    def extension(self) -> str:
        return "ogg" if self.mode == RecordingModeChoices.TRANSCRIPT.value else "mp4"

    @property
    def is_saved(self) -> bool:
        return self.status in RecordingStatusChoices.saved_statuses()


class RecordingAccess(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User or team access mapping for recordings (`meet_recording_access`)."""

    __tablename__ = "meet_recording_access"
    __table_args__ = (
        Index(
            "unique_recording_user",
            "user_id",
            "recording_id",
            unique=True,
            postgresql_where=text("user_id IS NOT NULL"),
        ),
        Index(
            "unique_recording_team",
            "team",
            "recording_id",
            unique=True,
            postgresql_where=text("team > ''"),
        ),
        CheckConstraint(
            "(user_id IS NOT NULL AND team = '') OR (user_id IS NULL AND team > '')",
            name="check_recording_access_either_user_or_team",
        ),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="CASCADE"),
        nullable=True,
    )
    team: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    role: Mapped[str] = mapped_column(
        String(20), default=RoleChoices.MEMBER.value, nullable=False
    )
    recording_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_recording.id", ondelete="CASCADE"),
        nullable=False,
    )

    recording: Mapped[Recording] = relationship(back_populates="accesses")
    user: Mapped[User | None] = relationship()


class Application(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """External client application credentials (`meet_application`)."""

    __tablename__ = "meet_application"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    client_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    client_secret: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    client_secret_sha256: Mapped[str | None] = mapped_column(String(255), nullable=True)
    scopes: Mapped[list[str]] = mapped_column(
        StringArrayType, default=list, server_default=text("'{}'::varchar[]"), nullable=False
    )

    allowed_domains: Mapped[list[ApplicationDomain]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationDomain(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Authorized delegation domains for an Application (`meet_application_domain`)."""

    __tablename__ = "meet_application_domain"
    __table_args__ = (
        UniqueConstraint("application_id", "domain", name="uq_meet_application_domain_app_domain"),
    )

    domain: Mapped[str] = mapped_column(String(253), nullable=False)
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_application.id", ondelete="CASCADE"),
        nullable=False,
    )

    application: Mapped[Application] = relationship(back_populates="allowed_domains")


class File(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-uploaded media file (`file`), e.g. virtual backgrounds."""

    __tablename__ = "file"
    __table_args__ = (
        Index("file_creator_730cce_idx", "creator_id", "type", desc("created_at")),
    )

    type: Mapped[str] = mapped_column(String(25), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    creator_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="RESTRICT"),
        nullable=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    hard_deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    upload_state: Mapped[str] = mapped_column(
        String(25), default=FileUploadStateChoices.PENDING.value, nullable=False
    )
    mimetype: Mapped[str | None] = mapped_column(String(255), nullable=True)
    size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    malware_detection_info: Mapped[dict[str, Any] | None] = mapped_column(
        JSONBType, default=dict, nullable=True
    )

    creator: Mapped[User | None] = relationship(back_populates="files_created")

    @property
    def is_ready(self) -> bool:
        return self.upload_state == FileUploadStateChoices.READY.value

    def get_file_key(self, upload_path: str = "files") -> str:
        _, ext = splitext(self.filename)
        return f"{upload_path}/{self.id!s}{ext}"

    def get_temporary_file_key(self, tmp_path: str = "tmp/files") -> str:
        _, ext = splitext(self.filename)
        return f"{tmp_path}/{self.id!s}{ext}"

    def get_abilities(self, user_id: uuid.UUID | None) -> dict[str, bool]:
        is_creator = user_id is not None and self.creator_id == user_id
        is_deleted = self.deleted_at is not None
        can_update = is_creator and not is_deleted
        return {
            "destroy": is_creator and not is_deleted,
            "hard_delete": is_creator,
            "retrieve": is_creator,
            "media_auth": is_creator and not is_deleted,
            "partial_update": can_update,
            "update": can_update,
            "upload_ended": can_update,
        }
