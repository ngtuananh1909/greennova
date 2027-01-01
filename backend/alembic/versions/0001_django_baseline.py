"""Django baseline schema: pg_trgm extension + 9 core + 19 existing hopro tables.

Existing Django-migrated PostgreSQL databases can run:
    alembic stamp 0001_django_baseline
    alembic upgrade head

Fresh PostgreSQL databases run:
    alembic upgrade head

Revision ID: 0001_django_baseline
Revises:
Create Date: 2027-01-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_django_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _jsonb() -> sa.types.TypeEngine:
    return postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def _uuid() -> sa.types.TypeEngine:
    return postgresql.UUID(as_uuid=True).with_variant(sa.Uuid(as_uuid=True), "sqlite")


def _str_array() -> sa.types.TypeEngine:
    return postgresql.ARRAY(sa.String(50)).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    # ------------------------------------------------------------------
    # 9 Core Tables
    # ------------------------------------------------------------------
    op.create_table(
        "meet_user",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("password", sa.String(128), nullable=False, server_default=""),
        sa.Column("last_login", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("sub", sa.String(255), nullable=True, unique=True),
        sa.Column("email", sa.String(254), nullable=True),
        sa.Column("admin_email", sa.String(254), nullable=True, unique=True),
        sa.Column("full_name", sa.String(100), nullable=True),
        sa.Column("short_name", sa.String(100), nullable=True),
        sa.Column("language", sa.String(10), nullable=False, server_default="en-us"),
        sa.Column("timezone", sa.String(63), nullable=False, server_default="UTC"),
        sa.Column("default_room_access_level", sa.String(50), nullable=True),
        sa.Column("default_room_configuration", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("default_room_encryption_mode", sa.String(20), nullable=False, server_default="none"),
        sa.Column("is_device", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_staff", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.create_index("user_email_idx", "meet_user", ["email"])
    if is_pg:
        op.execute(
            "CREATE UNIQUE INDEX unique_email_when_sub_is_null "
            "ON meet_user (lower(email)) WHERE sub IS NULL"
        )

    op.create_table(
        "meet_resource",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "meet_resource_access",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("resource_id", _uuid(), sa.ForeignKey("meet_resource.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="member"),
        sa.UniqueConstraint("user_id", "resource_id", name="resource_access_unique_user_resource"),
    )

    op.create_table(
        "meet_room",
        sa.Column("resource_id", _uuid(), sa.ForeignKey("meet_resource.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("name", sa.String(500), nullable=False),
        sa.Column("slug", sa.String(100), nullable=True, unique=True),
        sa.Column("access_level", sa.String(50), nullable=False, server_default="public"),
        sa.Column("encryption_mode", sa.String(20), nullable=False, server_default="none"),
        sa.Column("configuration", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pin_code", sa.Text(), nullable=True, unique=True),
        sa.Column("last_started_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "meet_recording",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("room_id", _uuid(), sa.ForeignKey("meet_room.resource_id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(50), nullable=False, server_default="initiated"),
        sa.Column("worker_id", sa.String(255), nullable=True),
        sa.Column("mode", sa.String(20), nullable=False, server_default="screen_recording"),
        sa.Column("options", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("external_process_id", sa.String(255), nullable=True, unique=True),
    )
    if is_pg:
        op.execute(
            "CREATE UNIQUE INDEX unique_initiated_or_active_recording_per_room "
            "ON meet_recording (room_id) WHERE status IN ('active', 'initiated')"
        )

    op.create_table(
        "meet_recording_access",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="CASCADE"), nullable=True),
        sa.Column("team", sa.String(100), nullable=False, server_default=""),
        sa.Column("role", sa.String(20), nullable=False, server_default="member"),
        sa.Column("recording_id", _uuid(), sa.ForeignKey("meet_recording.id", ondelete="CASCADE"), nullable=False),
        sa.CheckConstraint(
            "(user_id IS NOT NULL AND team = '') OR (user_id IS NULL AND team > '')",
            name="check_recording_access_either_user_or_team",
        ),
    )
    if is_pg:
        op.execute(
            "CREATE UNIQUE INDEX unique_recording_user "
            "ON meet_recording_access (user_id, recording_id) WHERE user_id IS NOT NULL"
        )
        op.execute(
            "CREATE UNIQUE INDEX unique_recording_team "
            "ON meet_recording_access (team, recording_id) WHERE team > ''"
        )

    op.create_table(
        "meet_application",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("client_id", sa.String(100), nullable=False, unique=True),
        sa.Column("client_secret", sa.String(255), nullable=False, server_default=""),
        sa.Column("client_secret_sha256", sa.String(255), nullable=True),
        sa.Column("scopes", _str_array(), nullable=False, server_default=sa.text("'{}'") if is_pg else "[]"),
    )

    op.create_table(
        "meet_application_domain",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("domain", sa.String(253), nullable=False),
        sa.Column("application_id", _uuid(), sa.ForeignKey("meet_application.id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("application_id", "domain", name="uq_meet_application_domain_app_domain"),
    )

    op.create_table(
        "file",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("type", sa.String(25), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("creator_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hard_deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("upload_state", sa.String(25), nullable=False, server_default="pending"),
        sa.Column("mimetype", sa.String(255), nullable=True),
        sa.Column("size", sa.BigInteger(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("malware_detection_info", _jsonb(), nullable=True),
    )
    op.create_index("file_creator_730cce_idx", "file", ["creator_id", "type", sa.text("created_at DESC")])

    # ------------------------------------------------------------------
    # 19 Existing HopRo Tables (Pre-Hardening Baseline)
    # ------------------------------------------------------------------
    op.create_table(
        "hopro_nguoi_dung",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("employee_id", sa.String(64), nullable=True, unique=True),
        sa.Column("department", sa.String(128), nullable=False, server_default=""),
        sa.Column("role", sa.String(20), nullable=False, server_default="participant"),
        sa.Column("font_scale", sa.String(8), nullable=False, server_default="1.0"),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("failed_login_count", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_locked_by_admin", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("auth_source", sa.String(20), nullable=False, server_default="employee_id"),
        sa.Column("avatar_data", sa.Text(), nullable=False, server_default=""),
        sa.Column("enrollment_state", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_cuoc_hop",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("room_id", _uuid(), sa.ForeignKey("meet_room.resource_id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False, server_default="in_room"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("chair_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("secretary_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="scheduled"),
        sa.Column("retention_days", sa.SmallInteger(), nullable=True),
        sa.Column("audio_delete_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_dong_y",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=True),
        sa.Column("purpose", sa.String(32), nullable=False),
        sa.Column("consent_version", sa.String(64), nullable=False, server_default="v1.0"),
        sa.Column("consent_text_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("client_meta", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
    )
    op.create_index("hopro_dong__user_id_45de34_idx", "hopro_dong_y", ["user_id", "purpose", "withdrawn_at"])

    op.create_table(
        "hopro_ho_so_giong",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("group_id", sa.SmallInteger(), nullable=False),
        sa.Column("merged_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("measured_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("probability", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "group_id", name="hopro_voice_profile_user_group_uniq"),
    )

    op.create_table(
        "hopro_nguoi_tham_du",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="CASCADE"), nullable=False),
        sa.Column("meeting_role", sa.String(20), nullable=False, server_default="participant"),
        sa.Column("has_consented", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_remote_playback_device", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("meeting_id", "user_id", name="hopro_participant_meeting_user_uniq"),
    )

    op.create_table(
        "hopro_tai_lieu",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_key", sa.String(512), nullable=False),
        sa.Column("original_name", sa.String(255), nullable=False),
        sa.Column("mime_type", sa.String(128), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("extracted_terms", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("extracted_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("uploaded_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_thu_muc_thu_tu_hop",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False),
        sa.Column("canonical_text", sa.String(255), nullable=False),
        sa.Column("category", sa.String(32), nullable=False, server_default="letter_acronym"),
        sa.Column("readings", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("source", sa.String(16), nullable=False, server_default="manual"),
    )

    op.create_table(
        "hopro_am_thanh",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("file_key", sa.String(512), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("delete_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("hopro_am_th_status_f8a326_idx", "hopro_am_thanh", ["status", "delete_at"])

    op.create_table(
        "hopro_doan",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False),
        sa.Column("speaker_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("start_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("end_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("snr_db", sa.Float(), nullable=False, server_default="20.0"),
        sa.Column("is_overlap", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("nbest_hypotheses", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("final_text", sa.Text(), nullable=False),
        sa.Column("audio_ref_id", _uuid(), sa.ForeignKey("hopro_am_thanh.id", ondelete="SET NULL"), nullable=True),
        sa.Column("asr_error", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("sequence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_doan_dac_biet",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("segment_id", _uuid(), sa.ForeignKey("hopro_doan.id", ondelete="CASCADE"), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("char_end", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("span_types", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("signals", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("resolution_text", sa.String(255), nullable=False, server_default=""),
        sa.Column("resolved_by", sa.String(32), nullable=False, server_default=""),
    )

    op.create_table(
        "hopro_tu_danh_dau",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("segment_id", _uuid(), sa.ForeignKey("hopro_doan.id", ondelete="CASCADE"), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("char_end", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("original_word", sa.String(255), nullable=False),
        sa.Column("replacement_word", sa.String(255), nullable=False, server_default=""),
        sa.Column("candidates", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("phonetic_group_id", sa.SmallInteger(), nullable=True),
        sa.Column("delta_score", sa.Float(), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="uncertain"),
        sa.Column("changed_by", sa.String(20), nullable=False, server_default="machine"),
        sa.Column("assigned_to_speaker", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_ket_luan",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("assignee_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("source_segment_ids", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("created_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("order_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_mau_bien_ban",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("file_key", sa.String(512), nullable=False),
        sa.Column("placeholders_valid", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("validation_report", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("uploaded_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_bien_ban",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("content_json", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("has_watermark", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("approved_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("signed_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("signed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_sha256", sa.String(64), nullable=False, server_default=""),
        sa.Column("return_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("template_id", _uuid(), sa.ForeignKey("hopro_mau_bien_ban.id", ondelete="SET NULL"), nullable=True),
        sa.Column("docx_key", sa.String(512), nullable=False, server_default=""),
        sa.Column("pdf_key", sa.String(512), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_thuat_ngu",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("category", sa.String(32), nullable=False, server_default="letter_acronym"),
        sa.Column("canonical_text", sa.String(255), nullable=False),
        sa.Column("vi_readings", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("en_readings", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("full_phrase", sa.String(255), nullable=False, server_default=""),
        sa.Column("learned_readings", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("source", sa.String(128), nullable=False, server_default=""),
        sa.Column("created_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    if is_pg:
        op.execute(
            "CREATE UNIQUE INDEX hopro_term_canonical_ci_uniq "
            "ON hopro_thuat_ngu (lower(canonical_text)) WHERE deleted_at IS NULL"
        )

    op.create_table(
        "hopro_cach_doc_hoc_duoc",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("term_id", _uuid(), sa.ForeignKey("hopro_thuat_ngu.id", ondelete="CASCADE"), nullable=False),
        sa.Column("heard_syllables", sa.String(255), nullable=False),
        sa.Column("hit_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("reviewed_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    if is_pg:
        op.execute(
            "CREATE UNIQUE INDEX hopro_pending_reading_term_syllables_uniq "
            "ON hopro_cach_doc_hoc_duoc (term_id, heard_syllables) WHERE status = 'pending'"
        )

    op.create_table(
        "hopro_don_vi_do",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("symbol", sa.String(64), nullable=False, unique=True),
        sa.Column("spoken_forms", _jsonb(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )

    op.create_table(
        "hopro_cau_hinh_luu_tru",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("default_retention_days", sa.SmallInteger(), nullable=False, server_default="7"),
        sa.Column("allow_secretary_override", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_by_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "hopro_nhat_ky_xoa_am_thanh",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), nullable=False),
        sa.Column("audio_id", _uuid(), nullable=False),
        sa.Column("file_key", sa.String(512), nullable=False),
        sa.Column("scheduled_delete_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("error_code", sa.String(128), nullable=False, server_default=""),
    )


def downgrade() -> None:
    for table_name in (
        "hopro_nhat_ky_xoa_am_thanh",
        "hopro_cau_hinh_luu_tru",
        "hopro_don_vi_do",
        "hopro_cach_doc_hoc_duoc",
        "hopro_thuat_ngu",
        "hopro_bien_ban",
        "hopro_mau_bien_ban",
        "hopro_ket_luan",
        "hopro_tu_danh_dau",
        "hopro_doan_dac_biet",
        "hopro_doan",
        "hopro_am_thanh",
        "hopro_thu_muc_thu_tu_hop",
        "hopro_tai_lieu",
        "hopro_nguoi_tham_du",
        "hopro_ho_so_giong",
        "hopro_dong_y",
        "hopro_cuoc_hop",
        "hopro_nguoi_dung",
        "file",
        "meet_application_domain",
        "meet_application",
        "meet_recording_access",
        "meet_recording",
        "meet_room",
        "meet_resource_access",
        "meet_resource",
        "meet_user",
    ):
        op.drop_table(table_name)
