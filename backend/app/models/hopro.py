"""SQLAlchemy 2.0 models for all 19 existing HopRo tables + 4 new hardened tables."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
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
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    UUIDType,
    utcnow,
)

if TYPE_CHECKING:
    from app.models.core import Room, User


class HoproRole(StrEnum):
    """Four least-privilege system roles in HopRo."""

    PARTICIPANT = "participant"
    SECRETARY = "secretary"
    CHAIR = "chair"
    ADMIN = "admin"


class FontScale(StrEnum):
    """Supported root accessibility font scale presets."""

    STANDARD = "1.0"
    LARGE = "1.2"
    EXTRA_LARGE = "1.35"


class AuthSource(StrEnum):
    """Authentication origin for a HopRo user profile."""

    OIDC = "oidc"
    EMPLOYEE_ID = "employee_id"


class ConsentPurpose(StrEnum):
    """Legally separated consent purposes (Luat 91/2025 & ND 356/2025)."""

    VOICE_PROFILE = "voice_profile"
    MODEL_IMPROVEMENT = "model_improvement"
    MEETING_RECORDING = "meeting_recording"


class MeetingMode(StrEnum):
    """Physical/remote configuration for a HopRo meeting."""

    IN_ROOM = "in_room"
    ONLINE = "online"
    HYBRID = "hybrid"


class MeetingStatus(StrEnum):
    """Lifecycle states of a HopRo meeting."""

    SCHEDULED = "scheduled"
    LIVE = "live"
    PAUSED = "paused"
    PROCESSING = "processing"
    PROCESSING_FAILED = "processing_failed"
    DRAFT = "draft"
    WAITING_SIGN = "waiting_sign"
    RETURNED = "returned"
    SIGNED = "signed"
    CANCELLED = "cancelled"


class AudioStatus(StrEnum):
    """Storage lifecycle states for encrypted meeting audio."""

    ACTIVE = "active"
    DELETED = "deleted"
    DELETE_FAILED = "delete_failed"


class MarkedWordStatus(StrEnum):
    """Review and provenance states for marked transcript words."""

    CHANGED = "changed"
    UNCERTAIN = "uncertain"
    LLM_GUESS = "llm_guess"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


class ChangeActor(StrEnum):
    """Actor responsible for a transcript word transformation."""

    MACHINE = "machine"
    RULE = "rule"
    LLM = "llm"
    SPEAKER = "speaker"
    SECRETARY = "secretary"


class MinutesStatus(StrEnum):
    """Workflow states for meeting minutes (bien_ban)."""

    DRAFT = "draft"
    REVIEWED = "reviewed"
    WAITING_SIGN = "waiting_sign"
    RETURNED = "returned"
    SIGNED = "signed"


class TermCategory(StrEnum):
    """Classification categories for BSR terminology entries."""

    LETTER_ACRONYM = "letter_acronym"
    VI_ACRONYM = "vi_acronym"
    ENGLISH = "english"
    PROPER_NOUN = "proper_noun"


class LearnedReadingStatus(StrEnum):
    """Review status for text-only self-learned reading candidates."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class DeletionOutcome(StrEnum):
    """Execution outcome for immutable audio deletion audit logs."""

    DELETED = "deleted"
    FAILED = "failed"


class PipelineJobStatus(StrEnum):
    """Execution state for post-meeting and AI pipeline jobs."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class HoproUserProfile(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """1:1 extension of `meet_user` (`hopro_nguoi_dung`)."""

    __tablename__ = "hopro_nguoi_dung"
    __table_args__ = (
        Index("ix_hopro_nguoi_dung_role_locked", "role", "is_locked_by_admin"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    employee_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    department: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    role: Mapped[str] = mapped_column(
        String(20), default=HoproRole.PARTICIPANT.value, nullable=False
    )
    font_scale: Mapped[str] = mapped_column(
        String(8), default=FontScale.STANDARD.value, nullable=False
    )
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    failed_login_count: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_locked_by_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    auth_source: Mapped[str] = mapped_column(
        String(20), default=AuthSource.EMPLOYEE_ID.value, nullable=False
    )
    avatar_data: Mapped[str] = mapped_column(Text, default="", nullable=False)
    avatar_file_key: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    enrollment_state: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )

    user: Mapped[User] = relationship(back_populates="hopro_profile")


class ConsentRecord(UUIDPrimaryKeyMixin, Base):
    """Immutable-history consent ledger (`hopro_dong_y`)."""

    __tablename__ = "hopro_dong_y"
    __table_args__ = (
        Index("hopro_dong__user_id_45de34_idx", "user_id", "purpose", "withdrawn_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="CASCADE"),
        nullable=False,
    )
    meeting_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=True,
    )
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    consent_version: Mapped[str] = mapped_column(String(64), default="v1.0", nullable=False)
    consent_text_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    client_meta: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )


class VoiceProfileGroup(UUIDPrimaryKeyMixin, Base):
    """Per-user Bayesian probability for 13 phonetic merger groups (`hopro_ho_so_giong`)."""

    __tablename__ = "hopro_ho_so_giong"
    __table_args__ = (
        UniqueConstraint("user_id", "group_id", name="hopro_voice_profile_user_group_uniq"),
        CheckConstraint("group_id BETWEEN 1 AND 13", name="group_id_range"),
        CheckConstraint("merged_count <= measured_count", name="merged_le_measured"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="CASCADE"),
        nullable=False,
    )
    group_id: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    merged_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    measured_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    probability: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
        nullable=False,
    )


class HoproMeeting(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """HopRo meeting wrapper linked 1:1 with `meet_room` (`hopro_cuoc_hop`)."""

    __tablename__ = "hopro_cuoc_hop"
    __table_args__ = (
        Index("ix_hopro_cuoc_hop_status_scheduled_at", "status", desc("scheduled_at")),
        Index("ix_hopro_cuoc_hop_chair_status", "chair_id", "status"),
        Index("ix_hopro_cuoc_hop_secretary_status", "secretary_id", "status"),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_room.resource_id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    mode: Mapped[str] = mapped_column(
        String(16), default=MeetingMode.IN_ROOM.value, nullable=False
    )
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    chair_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="RESTRICT"),
        nullable=False,
    )
    secretary_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(24), default=MeetingStatus.SCHEDULED.value, nullable=False
    )
    retention_days: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    audio_delete_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="RESTRICT"),
        nullable=False,
    )

    room: Mapped[Room] = relationship(back_populates="hopro_meeting")
    participants: Mapped[list[MeetingParticipant]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    documents: Mapped[list[MeetingDocument]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    term_overrides: Mapped[list[MeetingTermOverride]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    audio_files: Mapped[list[MeetingAudio]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    segments: Mapped[list[TranscriptSegment]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    conclusions: Mapped[list[MeetingConclusion]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    minutes: Mapped[MeetingMinutes | None] = relationship(
        back_populates="meeting", uselist=False, cascade="all, delete-orphan"
    )
    pipeline_jobs: Mapped[list[HoproPipelineJob]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )


class MeetingParticipant(UUIDPrimaryKeyMixin, Base):
    """Explicit meeting membership, role, and consent state (`hopro_nguoi_tham_du`)."""

    __tablename__ = "hopro_nguoi_tham_du"
    __table_args__ = (
        UniqueConstraint("meeting_id", "user_id", name="hopro_participant_meeting_user_uniq"),
    )

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="CASCADE"),
        nullable=False,
    )
    meeting_role: Mapped[str] = mapped_column(
        String(20), default=HoproRole.PARTICIPANT.value, nullable=False
    )
    has_consented: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_remote_playback_device: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    meeting: Mapped[HoproMeeting] = relationship(back_populates="participants")


class MeetingDocument(UUIDPrimaryKeyMixin, Base):
    """Uploaded meeting document with extracted terminology (`hopro_tai_lieu`)."""

    __tablename__ = "hopro_tai_lieu"

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_key: Mapped[str] = mapped_column(String(512), nullable=False)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    extracted_terms: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    extracted_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    meeting: Mapped[HoproMeeting] = relationship(back_populates="documents")


class MeetingTermOverride(UUIDPrimaryKeyMixin, Base):
    """Per-meeting terminology entries and readings (`hopro_thu_muc_thu_tu_hop`)."""

    __tablename__ = "hopro_thu_muc_thu_tu_hop"
    __table_args__ = (
        Index(
            "uq_hopro_meeting_term_ci",
            "meeting_id",
            func.lower(text("canonical_text")),
            unique=True,
        ),
    )

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=False,
    )
    canonical_text: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(
        String(32), default=TermCategory.LETTER_ACRONYM.value, nullable=False
    )
    readings: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(16), default="manual", nullable=False)

    meeting: Mapped[HoproMeeting] = relationship(back_populates="term_overrides")


class MeetingAudio(UUIDPrimaryKeyMixin, Base):
    """Encrypted meeting audio metadata (`hopro_am_thanh`)."""

    __tablename__ = "hopro_am_thanh"
    __table_args__ = (
        Index("hopro_am_th_status_f8a326_idx", "status", "delete_at"),
        UniqueConstraint("file_key", name="uq_hopro_am_thanh_file_key"),
        CheckConstraint("duration_ms >= 0", name="duration_nonneg"),
    )

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    file_key: Mapped[str] = mapped_column(String(512), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    delete_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default=AudioStatus.ACTIVE.value, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    meeting: Mapped[HoproMeeting] = relationship(back_populates="audio_files")
    segments: Mapped[list[TranscriptSegment]] = relationship(back_populates="audio_ref")


class TranscriptSegment(UUIDPrimaryKeyMixin, Base):
    """Speech segment (`hopro_doan`) with N-best ASR hypotheses and audio reference."""

    __tablename__ = "hopro_doan"
    __table_args__ = (
        Index("ix_hopro_doan_meeting_start_seq", "meeting_id", "start_ms", "sequence"),
    )

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=False,
    )
    speaker_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    start_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    snr_db: Mapped[float] = mapped_column(Float, default=20.0, nullable=False)
    is_overlap: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    nbest_hypotheses: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    final_text: Mapped[str] = mapped_column(Text, nullable=False)
    audio_ref_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("hopro_am_thanh.id", ondelete="SET NULL"),
        nullable=True,
    )
    asr_error: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    meeting: Mapped[HoproMeeting] = relationship(back_populates="segments")
    audio_ref: Mapped[MeetingAudio | None] = relationship(back_populates="segments")
    special_spans: Mapped[list[SpecialSpan]] = relationship(
        back_populates="segment", cascade="all, delete-orphan"
    )
    marked_words: Mapped[list[MarkedWord]] = relationship(
        back_populates="segment", cascade="all, delete-orphan"
    )
    conclusion_links: Mapped[list[ConclusionSegmentLink]] = relationship(
        back_populates="segment"
    )


class SpecialSpan(UUIDPrimaryKeyMixin, Base):
    """Merged post-ASR detector hits on a segment (`hopro_doan_dac_biet`)."""

    __tablename__ = "hopro_doan_dac_biet"

    segment_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_doan.id", ondelete="CASCADE"),
        nullable=False,
    )
    char_start: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    span_types: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    signals: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    resolution_text: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    resolved_by: Mapped[str] = mapped_column(String(32), default="", nullable=False)

    segment: Mapped[TranscriptSegment] = relationship(back_populates="special_spans")


class MarkedWord(UUIDPrimaryKeyMixin, Base):
    """Tracked phonetic, rule, LLM, or human word change (`hopro_tu_danh_dau`)."""

    __tablename__ = "hopro_tu_danh_dau"
    __table_args__ = (
        Index("ix_hopro_tu_danh_dau_segment_status", "segment_id", "status"),
        Index(
            "ix_hopro_tu_danh_dau_speaker_status_exp",
            "assigned_to_speaker",
            "status",
            "expires_at",
        ),
    )

    segment_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_doan.id", ondelete="CASCADE"),
        nullable=False,
    )
    char_start: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    original_word: Mapped[str] = mapped_column(String(255), nullable=False)
    replacement_word: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    candidates: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    phonetic_group_id: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    delta_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20), default=MarkedWordStatus.UNCERTAIN.value, nullable=False
    )
    changed_by: Mapped[str] = mapped_column(
        String(20), default=ChangeActor.MACHINE.value, nullable=False
    )
    assigned_to_speaker: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    segment: Mapped[TranscriptSegment] = relationship(back_populates="marked_words")


class MeetingConclusion(UUIDPrimaryKeyMixin, Base):
    """Structured meeting conclusion (`hopro_ket_luan`) linked to >= 1 segment."""

    __tablename__ = "hopro_ket_luan"

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_segment_ids: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    meeting: Mapped[HoproMeeting] = relationship(back_populates="conclusions")
    segment_links: Mapped[list[ConclusionSegmentLink]] = relationship(
        back_populates="conclusion", cascade="all, delete-orphan"
    )


class MinutesTemplate(UUIDPrimaryKeyMixin, Base):
    """Admin-managed Word `.docx` minutes template (`hopro_mau_bien_ban`)."""

    __tablename__ = "hopro_mau_bien_ban"
    __table_args__ = (
        Index(
            "uq_hopro_template_single_active",
            "is_active",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
    )

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_key: Mapped[str] = mapped_column(String(512), nullable=False)
    placeholders_valid: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validation_report: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class MeetingMinutes(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Meeting minutes (`hopro_bien_ban`) with optimistic locking & AI watermark."""

    __tablename__ = "hopro_bien_ban"

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=MinutesStatus.DRAFT.value, nullable=False
    )
    content_json: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    has_watermark: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    signed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    content_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    return_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("hopro_mau_bien_ban.id", ondelete="SET NULL"),
        nullable=True,
    )
    docx_key: Mapped[str] = mapped_column(String(512), default="", nullable=False)
    pdf_key: Mapped[str] = mapped_column(String(512), default="", nullable=False)

    meeting: Mapped[HoproMeeting] = relationship(back_populates="minutes")
    revisions: Mapped[list[MeetingMinutesRevision]] = relationship(
        back_populates="minutes", cascade="all, delete-orphan"
    )


class TerminologyEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Global BSR terminology dictionary entry (`hopro_thuat_ngu`)."""

    __tablename__ = "hopro_thuat_ngu"
    __table_args__ = (
        Index(
            "hopro_term_canonical_ci_uniq",
            func.lower(text("canonical_text")),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    category: Mapped[str] = mapped_column(
        String(32), default=TermCategory.LETTER_ACRONYM.value, nullable=False
    )
    canonical_text: Mapped[str] = mapped_column(String(255), nullable=False)
    vi_readings: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    en_readings: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    full_phrase: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    learned_readings: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    pending_readings: Mapped[list[PendingLearnedReading]] = relationship(
        back_populates="term", cascade="all, delete-orphan"
    )


class PendingLearnedReading(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Text-only self-learning queue (`hopro_cach_doc_hoc_duoc`)."""

    __tablename__ = "hopro_cach_doc_hoc_duoc"
    __table_args__ = (
        Index(
            "hopro_pending_reading_term_syllables_uniq",
            "term_id",
            "heard_syllables",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    term_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_thuat_ngu.id", ondelete="CASCADE"),
        nullable=False,
    )
    heard_syllables: Mapped[str] = mapped_column(String(255), nullable=False)
    hit_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default=LearnedReadingStatus.PENDING.value, nullable=False
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    term: Mapped[TerminologyEntry] = relationship(back_populates="pending_readings")


class MeasurementUnit(UUIDPrimaryKeyMixin, Base):
    """Admin-managed measurement units (`hopro_don_vi_do`)."""

    __tablename__ = "hopro_don_vi_do"

    symbol: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    spoken_forms: Mapped[list[Any]] = mapped_column(
        JSONBType, default=list, server_default=text("'[]'::jsonb"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RetentionPolicy(UUIDPrimaryKeyMixin, Base):
    """Singleton audio retention configuration (`hopro_cau_hinh_luu_tru`)."""

    __tablename__ = "hopro_cau_hinh_luu_tru"
    __table_args__ = (
        CheckConstraint("singleton_key = 1", name="singleton_key_one"),
        CheckConstraint("default_retention_days IN (3, 7, 14)", name="retention_days_allowed"),
    )

    singleton_key: Mapped[int] = mapped_column(
        SmallInteger, default=1, server_default=text("1"), unique=True, nullable=False
    )
    default_retention_days: Mapped[int] = mapped_column(
        SmallInteger, default=7, nullable=False
    )
    allow_secretary_override: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    updated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
        nullable=False,
    )


class AudioDeletionAudit(UUIDPrimaryKeyMixin, Base):
    """Immutable content-free audio deletion audit (`hopro_nhat_ky_xoa_am_thanh`)."""

    __tablename__ = "hopro_nhat_ky_xoa_am_thanh"

    meeting_id: Mapped[uuid.UUID] = mapped_column(UUIDType, nullable=False)
    audio_id: Mapped[uuid.UUID] = mapped_column(UUIDType, nullable=False)
    file_key: Mapped[str] = mapped_column(String(512), nullable=False)
    scheduled_delete_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    error_code: Mapped[str] = mapped_column(String(128), default="", nullable=False)


# ---------------------------------------------------------------------------
# 4 NEW Hardened HopRo Tables (Phase 1)
# ---------------------------------------------------------------------------


class HoproAuditLog(UUIDPrimaryKeyMixin, Base):
    """Immutable content-free security & compliance audit log (`hopro_audit_logs`, NFR-016)."""

    __tablename__ = "hopro_audit_logs"
    __table_args__ = (
        Index("ix_hopro_audit_logs_event_created", "event_type", "created_at"),
        Index("ix_hopro_audit_logs_actor_created", "actor_user_id", "created_at"),
    )

    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[uuid.UUID | None] = mapped_column(UUIDType, nullable=True)
    ip_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )


class HoproPipelineJob(UUIDPrimaryKeyMixin, Base):
    """Post-meeting & AI pipeline execution tracker (`hopro_pipeline_jobs`, FR-031)."""

    __tablename__ = "hopro_pipeline_jobs"
    __table_args__ = (
        Index(
            "ix_hopro_pipeline_jobs_meeting_type_created",
            "meeting_id",
            "job_type",
            "created_at",
        ),
        CheckConstraint("progress_pct BETWEEN 0 AND 100", name="progress_pct_range"),
        CheckConstraint("attempts >= 0", name="attempts_nonneg"),
    )

    meeting_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default=PipelineJobStatus.QUEUED.value, nullable=False
    )
    current_step: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    progress_pct: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    attempts: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    celery_task_id: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    error_code: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    meeting: Mapped[HoproMeeting] = relationship(back_populates="pipeline_jobs")


class MeetingMinutesRevision(UUIDPrimaryKeyMixin, Base):
    """Immutable version snapshot of meeting minutes (`hopro_bien_ban_revisions`)."""

    __tablename__ = "hopro_bien_ban_revisions"
    __table_args__ = (
        UniqueConstraint(
            "minutes_id",
            "version",
            name="uq_hopro_bien_ban_revisions_minutes_version",
        ),
    )

    minutes_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_bien_ban.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    content_json: Mapped[dict[str, Any]] = mapped_column(
        JSONBType, default=dict, server_default=text("'{}'::jsonb"), nullable=False
    )
    content_sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType,
        ForeignKey("meet_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    change_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, server_default=func.now(), nullable=False
    )

    minutes: Mapped[MeetingMinutes] = relationship(back_populates="revisions")


class ConclusionSegmentLink(Base):
    """FK join table replacing untyped JSONB `source_segment_ids` (`hopro_ket_luan_segments`)."""

    __tablename__ = "hopro_ket_luan_segments"

    conclusion_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_ket_luan.id", ondelete="CASCADE"),
        primary_key=True,
    )
    segment_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("hopro_doan.id", ondelete="RESTRICT"),
        primary_key=True,
    )

    conclusion: Mapped[MeetingConclusion] = relationship(back_populates="segment_links")
    segment: Mapped[TranscriptSegment] = relationship(back_populates="conclusion_links")
