"""Tests verifying SQLAlchemy 2.0 metadata integrity for all 32 tables and zero Django imports."""

from pathlib import Path

import app.models  # noqa: F401
from app.db.base import Base

EXPECTED_CORE_TABLES = {
    "meet_user",
    "meet_resource",
    "meet_resource_access",
    "meet_room",
    "meet_recording",
    "meet_recording_access",
    "meet_application",
    "meet_application_domain",
    "file",
}

EXPECTED_EXISTING_HOPRO_TABLES = {
    "hopro_nguoi_dung",
    "hopro_dong_y",
    "hopro_ho_so_giong",
    "hopro_cuoc_hop",
    "hopro_nguoi_tham_du",
    "hopro_tai_lieu",
    "hopro_thu_muc_thu_tu_hop",
    "hopro_am_thanh",
    "hopro_doan",
    "hopro_doan_dac_biet",
    "hopro_tu_danh_dau",
    "hopro_ket_luan",
    "hopro_mau_bien_ban",
    "hopro_bien_ban",
    "hopro_thuat_ngu",
    "hopro_cach_doc_hoc_duoc",
    "hopro_don_vi_do",
    "hopro_cau_hinh_luu_tru",
    "hopro_nhat_ky_xoa_am_thanh",
}

EXPECTED_NEW_HOPRO_TABLES = {
    "hopro_audit_logs",
    "hopro_pipeline_jobs",
    "hopro_bien_ban_revisions",
    "hopro_ket_luan_segments",
}


def test_all_32_tables_registered() -> None:
    actual = set(Base.metadata.tables.keys())
    expected = EXPECTED_CORE_TABLES | EXPECTED_EXISTING_HOPRO_TABLES | EXPECTED_NEW_HOPRO_TABLES
    assert actual == expected
    assert len(actual) == 32


def test_hardening_columns_and_constraints_present() -> None:
    tables = Base.metadata.tables

    assert "avatar_file_key" in tables["hopro_nguoi_dung"].c
    assert "singleton_key" in tables["hopro_cau_hinh_luu_tru"].c
    assert list(tables["hopro_ket_luan_segments"].primary_key.columns.keys()) == [
        "conclusion_id",
        "segment_id",
    ]

    voice_checks = {c.name for c in tables["hopro_ho_so_giong"].constraints}
    assert any("group_id_range" in (name or "") for name in voice_checks)
    assert any("merged_le_measured" in (name or "") for name in voice_checks)

    audio_constraints = {c.name for c in tables["hopro_am_thanh"].constraints}
    assert "uq_hopro_am_thanh_file_key" in audio_constraints

    revision_constraints = {c.name for c in tables["hopro_bien_ban_revisions"].constraints}
    assert "uq_hopro_bien_ban_revisions_minutes_version" in revision_constraints


def test_zero_django_imports_in_backend() -> None:
    backend_app_dir = Path(__file__).resolve().parent.parent / "app"
    for py_file in backend_app_dir.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert "import django" not in content, f"Forbidden django import in {py_file}"
        assert "from django" not in content, f"Forbidden django import in {py_file}"
