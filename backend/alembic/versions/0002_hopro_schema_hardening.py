"""Additive HopRo schema hardening, 4 new tables, constraints, indexes, and backfills.

Revision ID: 0002_hopro_schema_hardening
Revises: 0001_django_baseline
Create Date: 2027-01-01 00:01:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_hopro_schema_hardening"
down_revision: str | Sequence[str] | None = "0001_django_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _jsonb() -> sa.types.TypeEngine:
    return postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def _uuid() -> sa.types.TypeEngine:
    return postgresql.UUID(as_uuid=True).with_variant(sa.Uuid(as_uuid=True), "sqlite")


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    # 1. Create 4 new tables
    op.create_table(
        "hopro_audit_logs",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("actor_user_id", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("target_type", sa.String(64), nullable=False),
        sa.Column("target_id", _uuid(), nullable=True),
        sa.Column("ip_hash", sa.String(64), nullable=False, server_default=""),
        sa.Column("metadata_json", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_hopro_audit_logs_event_created", "hopro_audit_logs", ["event_type", "created_at"])
    op.create_index("ix_hopro_audit_logs_actor_created", "hopro_audit_logs", ["actor_user_id", "created_at"])

    op.create_table(
        "hopro_pipeline_jobs",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("meeting_id", _uuid(), sa.ForeignKey("hopro_cuoc_hop.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_type", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("current_step", sa.String(64), nullable=False, server_default=""),
        sa.Column("progress_pct", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("attempts", sa.SmallInteger(), nullable=False, server_default="0"),
        sa.Column("celery_task_id", sa.String(255), nullable=False, server_default=""),
        sa.Column("error_code", sa.String(128), nullable=False, server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("progress_pct BETWEEN 0 AND 100", name="ck_hopro_pipeline_jobs_progress_pct_range"),
        sa.CheckConstraint("attempts >= 0", name="ck_hopro_pipeline_jobs_attempts_nonneg"),
    )
    op.create_index(
        "ix_hopro_pipeline_jobs_meeting_type_created",
        "hopro_pipeline_jobs",
        ["meeting_id", "job_type", "created_at"],
    )

    op.create_table(
        "hopro_bien_ban_revisions",
        sa.Column("id", _uuid(), primary_key=True, nullable=False),
        sa.Column("minutes_id", _uuid(), sa.ForeignKey("hopro_bien_ban.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("content_json", _jsonb(), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("content_sha256", sa.String(64), nullable=False, server_default=""),
        sa.Column("changed_by", _uuid(), sa.ForeignKey("meet_user.id", ondelete="SET NULL"), nullable=True),
        sa.Column("change_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("minutes_id", "version", name="uq_hopro_bien_ban_revisions_minutes_version"),
    )

    op.create_table(
        "hopro_ket_luan_segments",
        sa.Column("conclusion_id", _uuid(), sa.ForeignKey("hopro_ket_luan.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("segment_id", _uuid(), sa.ForeignKey("hopro_doan.id", ondelete="RESTRICT"), primary_key=True, nullable=False),
    )

    # 2. Hardening additions to existing tables
    op.add_column(
        "hopro_nguoi_dung",
        sa.Column("avatar_file_key", sa.String(512), nullable=False, server_default=""),
    )
    op.create_index("ix_hopro_nguoi_dung_role_locked", "hopro_nguoi_dung", ["role", "is_locked_by_admin"])

    op.add_column(
        "hopro_cau_hinh_luu_tru",
        sa.Column("singleton_key", sa.SmallInteger(), nullable=False, server_default="1"),
    )
    op.create_unique_constraint(
        "uq_hopro_cau_hinh_luu_tru_singleton_key",
        "hopro_cau_hinh_luu_tru",
        ["singleton_key"],
    )

    if is_pg:
        op.execute(
            "ALTER TABLE hopro_ho_so_giong "
            "ADD CONSTRAINT ck_hopro_ho_so_giong_group_id_range "
            "CHECK (group_id BETWEEN 1 AND 13) NOT VALID"
        )
        op.execute(
            "ALTER TABLE hopro_ho_so_giong "
            "VALIDATE CONSTRAINT ck_hopro_ho_so_giong_group_id_range"
        )
        op.execute(
            "ALTER TABLE hopro_ho_so_giong "
            "ADD CONSTRAINT ck_hopro_ho_so_giong_merged_le_measured "
            "CHECK (merged_count <= measured_count) NOT VALID"
        )
        op.execute(
            "ALTER TABLE hopro_ho_so_giong "
            "VALIDATE CONSTRAINT ck_hopro_ho_so_giong_merged_le_measured"
        )

        op.execute(
            "CREATE UNIQUE INDEX uq_hopro_meeting_term_ci "
            "ON hopro_thu_muc_thu_tu_hop (meeting_id, lower(canonical_text))"
        )

        op.create_unique_constraint(
            "uq_hopro_am_thanh_file_key", "hopro_am_thanh", ["file_key"]
        )
        op.execute(
            "ALTER TABLE hopro_am_thanh "
            "ADD CONSTRAINT ck_hopro_am_thanh_duration_nonneg "
            "CHECK (duration_ms >= 0) NOT VALID"
        )
        op.execute(
            "ALTER TABLE hopro_am_thanh "
            "VALIDATE CONSTRAINT ck_hopro_am_thanh_duration_nonneg"
        )

        op.execute(
            "CREATE UNIQUE INDEX uq_hopro_template_single_active "
            "ON hopro_mau_bien_ban (is_active) WHERE is_active = true"
        )

        op.execute(
            "ALTER TABLE hopro_cau_hinh_luu_tru "
            "ADD CONSTRAINT ck_hopro_cau_hinh_luu_tru_singleton_key_one "
            "CHECK (singleton_key = 1) NOT VALID"
        )
        op.execute(
            "ALTER TABLE hopro_cau_hinh_luu_tru "
            "VALIDATE CONSTRAINT ck_hopro_cau_hinh_luu_tru_singleton_key_one"
        )
        op.execute(
            "ALTER TABLE hopro_cau_hinh_luu_tru "
            "ADD CONSTRAINT ck_hopro_cau_hinh_luu_tru_retention_days_allowed "
            "CHECK (default_retention_days IN (3, 7, 14)) NOT VALID"
        )
        op.execute(
            "ALTER TABLE hopro_cau_hinh_luu_tru "
            "VALIDATE CONSTRAINT ck_hopro_cau_hinh_luu_tru_retention_days_allowed"
        )
    else:
        with op.batch_alter_table("hopro_am_thanh") as batch_op:
            batch_op.create_unique_constraint("uq_hopro_am_thanh_file_key", ["file_key"])

    op.create_index(
        "ix_hopro_doan_meeting_start_seq",
        "hopro_doan",
        ["meeting_id", "start_ms", "sequence"],
    )
    op.create_index(
        "ix_hopro_tu_danh_dau_segment_status",
        "hopro_tu_danh_dau",
        ["segment_id", "status"],
    )
    op.create_index(
        "ix_hopro_tu_danh_dau_speaker_status_exp",
        "hopro_tu_danh_dau",
        ["assigned_to_speaker", "status", "expires_at"],
    )
    op.create_index(
        "ix_hopro_cuoc_hop_status_scheduled_at",
        "hopro_cuoc_hop",
        ["status", sa.text("scheduled_at DESC")],
    )
    op.create_index(
        "ix_hopro_cuoc_hop_chair_status",
        "hopro_cuoc_hop",
        ["chair_id", "status"],
    )
    op.create_index(
        "ix_hopro_cuoc_hop_secretary_status",
        "hopro_cuoc_hop",
        ["secretary_id", "status"],
    )

    # 3. Zero-data-loss backfills (PostgreSQL JSONB -> relational tables)
    if is_pg:
        op.execute(
            """
            INSERT INTO hopro_ket_luan_segments (conclusion_id, segment_id)
            SELECT DISTINCT k.id, seg_uuid::uuid
            FROM hopro_ket_luan k
            CROSS JOIN LATERAL jsonb_array_elements_text(k.source_segment_ids) AS seg_uuid
            INNER JOIN hopro_doan d ON d.id = seg_uuid::uuid
            ON CONFLICT (conclusion_id, segment_id) DO NOTHING
            """
        )
        op.execute(
            """
            INSERT INTO hopro_bien_ban_revisions (
                id,
                minutes_id,
                version,
                status,
                content_json,
                content_sha256,
                changed_by,
                change_reason,
                created_at
            )
            SELECT
                b.id,
                b.id,
                b.version,
                b.status,
                b.content_json,
                b.content_sha256,
                COALESCE(b.signed_by_id, b.approved_by_id),
                'Backfilled baseline revision',
                b.updated_at
            FROM hopro_bien_ban b
            ON CONFLICT (minutes_id, version) DO NOTHING
            """
        )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    op.drop_index("ix_hopro_cuoc_hop_secretary_status", table_name="hopro_cuoc_hop")
    op.drop_index("ix_hopro_cuoc_hop_chair_status", table_name="hopro_cuoc_hop")
    op.drop_index("ix_hopro_cuoc_hop_status_scheduled_at", table_name="hopro_cuoc_hop")
    op.drop_index("ix_hopro_tu_danh_dau_speaker_status_exp", table_name="hopro_tu_danh_dau")
    op.drop_index("ix_hopro_tu_danh_dau_segment_status", table_name="hopro_tu_danh_dau")
    op.drop_index("ix_hopro_doan_meeting_start_seq", table_name="hopro_doan")

    if is_pg:
        op.execute("DROP INDEX IF EXISTS uq_hopro_template_single_active")
        op.execute("DROP INDEX IF EXISTS uq_hopro_meeting_term_ci")
        op.drop_constraint("ck_hopro_cau_hinh_luu_tru_retention_days_allowed", "hopro_cau_hinh_luu_tru", type_="check")
        op.drop_constraint("ck_hopro_cau_hinh_luu_tru_singleton_key_one", "hopro_cau_hinh_luu_tru", type_="check")
        op.drop_constraint("ck_hopro_am_thanh_duration_nonneg", "hopro_am_thanh", type_="check")
        op.drop_constraint("uq_hopro_am_thanh_file_key", "hopro_am_thanh", type_="unique")
        op.drop_constraint("ck_hopro_ho_so_giong_merged_le_measured", "hopro_ho_so_giong", type_="check")
        op.drop_constraint("ck_hopro_ho_so_giong_group_id_range", "hopro_ho_so_giong", type_="check")
    else:
        with op.batch_alter_table("hopro_am_thanh") as batch_op:
            batch_op.drop_constraint("uq_hopro_am_thanh_file_key", type_="unique")

    op.drop_constraint("uq_hopro_cau_hinh_luu_tru_singleton_key", "hopro_cau_hinh_luu_tru", type_="unique")
    op.drop_column("hopro_cau_hinh_luu_tru", "singleton_key")

    op.drop_index("ix_hopro_nguoi_dung_role_locked", table_name="hopro_nguoi_dung")
    op.drop_column("hopro_nguoi_dung", "avatar_file_key")

    op.drop_table("hopro_ket_luan_segments")
    op.drop_table("hopro_bien_ban_revisions")
    op.drop_index("ix_hopro_pipeline_jobs_meeting_type_created", table_name="hopro_pipeline_jobs")
    op.drop_table("hopro_pipeline_jobs")
    op.drop_index("ix_hopro_audit_logs_actor_created", table_name="hopro_audit_logs")
    op.drop_index("ix_hopro_audit_logs_event_created", table_name="hopro_audit_logs")
    op.drop_table("hopro_audit_logs")
