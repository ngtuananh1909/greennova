"""Tests for E06, E07 & E08: Normalization, LLM Review, Pending Words, Minutes, Governance & Retention."""

from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

import pytest

from core import factories

from hopro.constants import AI_DRAFT_WATERMARK, REQUIRED_TEMPLATE_PLACEHOLDERS
from hopro.models import (
    AudioDeletionAudit,
    AudioStatus,
    DeletionOutcome,
    HoproMeeting,
    LearnedReadingStatus,
    MarkedWord,
    MarkedWordStatus,
    MeasurementUnit,
    MeetingAudio,
    MeetingConclusion,
    MeetingMinutes,
    MinutesStatus,
    PendingLearnedReading,
    RetentionPolicy,
    TerminologyEntry,
    TranscriptSegment,
    VoiceProfileGroup,
)
from hopro.tasks.retention import purge_expired_audio
from hopro.tests.conftest import make_docx_bytes

pytestmark = pytest.mark.django_db


def _setup_meeting(chair_user, secretary_user, participant_user):
    room = factories.RoomFactory()
    meeting = HoproMeeting.objects.create(
        room=room,
        title="Họp tổng kết sản xuất",
        mode="in_room",
        scheduled_at=timezone.now(),
        chair=chair_user,
        secretary=secretary_user,
        created_by=secretary_user,
    )
    return meeting


def test_deterministic_luat_so_and_llm_review_guardrails(
    api_client, admin_user, chair_user, secretary_user, participant_user
):
    """AC-053/054/055/056/062/077: luat so normalizer, LLM candidate rejection, timeout fallback."""
    api_client.force_authenticate(user=admin_user)
    unit_resp = api_client.post(
        "/api/v1.0/hopro/units/",
        {"symbol": "MPa", "spoken_forms": ["mpa", "mê ga pát can"]},
        format="json",
    )
    assert unit_resp.status_code == 201

    meeting = _setup_meeting(chair_user, secretary_user, participant_user)
    seg = TranscriptSegment.objects.create(
        meeting=meeting,
        speaker=participant_user,
        raw_text=(
            "Đạt chín mươi lăm phần trăm, áp suất mười hai phẩy năm bar, "
            "van ba phẩy hai MPa, chi phí hai tỷ tám."
        ),
        final_text=(
            "Đạt chín mươi lăm phần trăm, áp suất mười hai phẩy năm bar, "
            "van ba phẩy hai MPa, chi phí hai tỷ tám."
        ),
    )

    sec_client = type(api_client)()
    sec_client.force_authenticate(user=secretary_user)
    norm_resp = sec_client.post(f"/api/v1.0/hopro/meetings/{meeting.id}/normalize/")
    assert norm_resp.status_code == 200
    assert norm_resp.json()["normalized_count"] >= 3
    assert norm_resp.json()["ambiguous_count"] == 1

    seg.refresh_from_db()
    assert "95%" in seg.final_text
    assert "12,5 bar" in seg.final_text
    assert "3,2 MPa" in seg.final_text
    assert "hai tỷ tám" in seg.final_text

    # Add an uncertain word with candidate list and verify out-of-list LLM select is rejected
    mw = MarkedWord.objects.create(
        segment=seg,
        original_word="cúi",
        candidates=["cuối", "cúi"],
        status=MarkedWordStatus.UNCERTAIN,
    )
    with override_settings(HOPRO_MOCK_LLM_HALLUCINATE=True):
        hall_resp = sec_client.post(f"/api/v1.0/hopro/meetings/{meeting.id}/review-marked/")
        assert hall_resp.status_code == 200
        assert hall_resp.json()["rejected_invalid"] >= 1
    mw.refresh_from_db()
    assert mw.status == MarkedWordStatus.UNCERTAIN
    assert mw.replacement_word == ""

    # Timeout fallback leaves transcript intact without error
    with override_settings(HOPRO_MOCK_LLM_TIMEOUT=True):
        timeout_resp = sec_client.post(f"/api/v1.0/hopro/meetings/{meeting.id}/review-marked/")
        assert timeout_resp.status_code == 200
        assert timeout_resp.json()["fallback_used"] is True

    # Anti-self-training: LLM review never touches voice profile or pending learned queue
    assert VoiceProfileGroup.objects.filter(user=participant_user).count() == 0
    assert PendingLearnedReading.objects.count() == 0


def test_pending_words_cap_expiry_and_atomic_resolve(
    api_client, chair_user, secretary_user, participant_user
):
    """AC-057/058/059/060: Max 10 pending words, 24h 410 expiry, atomic propagation."""
    term = TerminologyEntry.objects.create(
        category="letter_acronym",
        canonical_text="RFCC",
        vi_readings=["e-rờ ép xê xê"],
    )
    meeting = _setup_meeting(chair_user, secretary_user, participant_user)
    seg = TranscriptSegment.objects.create(
        meeting=meeting,
        speaker=participant_user,
        raw_text="Phân xưởng e-rờ ếp xê xê họp cúi tháng.",
        final_text="Phân xưởng e-rờ ếp xê xê họp cúi tháng.",
    )
    future = timezone.now() + timedelta(hours=23)
    words = [
        MarkedWord.objects.create(
            segment=seg,
            original_word="e-rờ ếp xê xê" if i == 0 else f"w{i}",
            candidates=["RFCC"] if i == 0 else [],
            phonetic_group_id=1 if i == 0 else None,
            status=MarkedWordStatus.UNCERTAIN,
            assigned_to_speaker=True,
            expires_at=future,
        )
        for i in range(12)
    ]

    api_client.force_authenticate(user=participant_user)
    queue_resp = api_client.get("/api/v1.0/hopro/me/pending-words/")
    assert queue_resp.status_code == 200
    assert len(queue_resp.json()["items"]) == 10

    # Other participant gets 403
    other_client = type(api_client)()
    other_client.force_authenticate(user=chair_user)
    assert (
        other_client.post(
            f"/api/v1.0/hopro/marked-words/{words[0].id}/resolve/",
            {"chosen_word": "RFCC"},
            format="json",
        ).status_code
        == 403
    )

    # Speaker resolves word 0 with term confirmation -> updates segment, voice profile & learned queue
    res_resp = api_client.post(
        f"/api/v1.0/hopro/marked-words/{words[0].id}/resolve/",
        {"chosen_word": "RFCC", "is_term_confirmation": True, "term_id": str(term.id)},
        format="json",
    )
    assert res_resp.status_code == 200
    assert res_resp.json()["profile_updated"] is True
    assert res_resp.json()["pending_reading_id"] is not None
    seg.refresh_from_db()
    assert "RFCC" in seg.final_text
    assert PendingLearnedReading.objects.filter(
        term=term, heard_syllables="e-rờ ếp xê xê", status=LearnedReadingStatus.PENDING
    ).exists()

    # Expired word returns 410 PENDING_WORD_EXPIRED
    words[1].expires_at = timezone.now() - timedelta(minutes=5)
    words[1].save(update_fields=["expires_at"])
    exp_resp = api_client.post(
        f"/api/v1.0/hopro/marked-words/{words[1].id}/resolve/",
        {"chosen_word": "ok"},
        format="json",
    )
    assert exp_resp.status_code == 410
    assert exp_resp.json()["error"]["code"] == "PENDING_WORD_EXPIRED"


def test_minutes_lifecycle_crosscheck_llm_gate_signing_and_export(
    api_client, chair_user, secretary_user, participant_user
):
    """AC-063..AC-072: Conclusion source check, mismatch, 409 gates, sign, return, export, 410 audio."""
    meeting = _setup_meeting(chair_user, secretary_user, participant_user)
    seg = TranscriptSegment.objects.create(
        meeting=meeting,
        speaker=participant_user,
        raw_text="Đạt 95% kế hoạch.",
        final_text="Đạt 95% kế hoạch.",
    )
    llm_mw = MarkedWord.objects.create(
        segment=seg,
        original_word="sắt đao",
        replacement_word="shutdown",
        status=MarkedWordStatus.LLM_GUESS,
    )

    sec_client = type(api_client)()
    sec_client.force_authenticate(user=secretary_user)

    # Empty conclusion source rejected (AC-064)
    bad_min = sec_client.post(
        f"/api/v1.0/hopro/meetings/{meeting.id}/minutes/",
        {"conclusions": [{"content": "Chưa có nguồn", "source_segment_ids": []}]},
        format="json",
    )
    assert bad_min.status_code == 400
    assert bad_min.json()["error"]["code"] == "CONCLUSION_SOURCE_REQUIRED"

    # Valid conclusion + draft creation with watermark
    MeetingConclusion.objects.create(
        meeting=meeting,
        content="Hoàn thành 95% kế hoạch.",
        source_segment_ids=[str(seg.id)],
        created_by=secretary_user,
    )
    min_resp = sec_client.post(
        f"/api/v1.0/hopro/meetings/{meeting.id}/minutes/",
        {},
        format="json",
    )
    assert min_resp.status_code == 201
    minutes_data = min_resp.json()
    minutes_id = minutes_data["id"]
    assert minutes_data["has_watermark"] is True
    assert minutes_data["watermark_text"] == AI_DRAFT_WATERMARK

    # Stale version conflict (AC-068)
    conflict_resp = sec_client.patch(
        f"/api/v1.0/hopro/minutes/{minutes_id}/",
        {"version": 999, "content_json": {"summary": "Sửa"}},
        format="json",
    )
    assert conflict_resp.status_code == 409
    assert conflict_resp.json()["error"]["code"] == "VERSION_CONFLICT"

    # Approve blocked while LLM đoán unapproved (AC-067)
    blocked_approve = sec_client.post(f"/api/v1.0/hopro/minutes/{minutes_id}/approve/", {}, format="json")
    assert blocked_approve.status_code == 409
    assert blocked_approve.json()["error"]["code"] == "UNAPPROVED_LLM_GUESS_REMAINING"

    # Edit summary with mismatched "92%" -> cross-check flags .wd.lech & approve LLM đoán
    patch_resp = sec_client.patch(
        f"/api/v1.0/hopro/minutes/{minutes_id}/",
        {
            "version": 1,
            "content_json": {"summary": "Tổng hợp đạt 92% kế hoạch."},
            "llm_guess_decisions": [{"marked_word_id": str(llm_mw.id), "decision": "approve"}],
        },
        format="json",
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["version"] == 2
    assert any(m["found_text"] == "92%" for m in patch_resp.json()["mismatches"])

    # Approve & send for signing
    ok_approve = sec_client.post(f"/api/v1.0/hopro/minutes/{minutes_id}/approve/", {}, format="json")
    assert ok_approve.status_code == 200
    assert ok_approve.json()["status"] == MinutesStatus.WAITING_SIGN

    # Chair return requires non-empty reason (AC-070)
    chair_client = type(api_client)()
    chair_client.force_authenticate(user=chair_user)
    assert (
        chair_client.post(
            f"/api/v1.0/hopro/minutes/{minutes_id}/return/",
            {"reason": "   "},
            format="json",
        ).status_code
        == 400
    )

    # Chair signs (AC-069)
    sign_resp = chair_client.post(f"/api/v1.0/hopro/minutes/{minutes_id}/sign/", {}, format="json")
    assert sign_resp.status_code == 200
    assert sign_resp.json()["status"] == MinutesStatus.SIGNED
    assert sign_resp.json()["has_watermark"] is False
    assert len(sign_resp.json()["content_sha256"]) == 64

    # Export docx and pdf (AC-071)
    docx_resp = chair_client.get(f"/api/v1.0/hopro/minutes/{minutes_id}/export/?format=docx")
    assert docx_resp.status_code == 200
    assert docx_resp.content[:2] == b"PK"

    pdf_resp = chair_client.get(f"/api/v1.0/hopro/minutes/{minutes_id}/export/?format=pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:4] == b"%PDF"


def test_admin_governance_templates_and_hourly_audio_purge(
    api_client, admin_user, chair_user, secretary_user, participant_user
):
    """AC-073..AC-082: Terms, learned queue, templates, retention & independent audio deletion."""
    api_client.force_authenticate(user=admin_user)

    # Duplicate term 409 & undo restore
    t1 = api_client.post(
        "/api/v1.0/hopro/terms/",
        {"category": "letter_acronym", "canonical_text": "CDU", "vi_readings": ["xê đê u"]},
        format="json",
    )
    assert t1.status_code == 201
    dup = api_client.post(
        "/api/v1.0/hopro/terms/",
        {"category": "letter_acronym", "canonical_text": "cdu"},
        format="json",
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_TERM"

    term_id = t1.json()["id"]
    assert api_client.delete(f"/api/v1.0/hopro/terms/{term_id}/").status_code == 200
    assert api_client.post(f"/api/v1.0/hopro/terms/{term_id}/restore/").status_code == 200

    # Pending learned reading approve -> promotes to thuat_ngu.learned_readings
    pending = PendingLearnedReading.objects.create(
        term_id=term_id,
        heard_syllables="xê đê ư",
        hit_count=3,
    )
    assert api_client.post(f"/api/v1.0/hopro/terms/pending/{pending.id}/approve/").status_code == 200
    assert "xê đê ư" in TerminologyEntry.objects.get(id=term_id).learned_readings

    # Template validation: missing {{conclusions}} -> 400 INVALID_TEMPLATE
    bad_tpl = SimpleUploadedFile(
        "bad.docx",
        make_docx_bytes("{{title}} {{date}}"),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    assert (
        api_client.post("/api/v1.0/hopro/templates/", {"file": bad_tpl}, format="multipart").status_code
        == 400
    )

    good_tpl = SimpleUploadedFile(
        "good.docx",
        make_docx_bytes(" ".join(REQUIRED_TEMPLATE_PLACEHOLDERS)),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    tpl_resp = api_client.post(
        "/api/v1.0/hopro/templates/",
        {"file": good_tpl, "name": "Mẫu chuẩn BSR"},
        format="multipart",
    )
    assert tpl_resp.status_code == 201
    assert tpl_resp.json()["placeholders_valid"] is True

    # Retention policy & hourly deletion independent of unsigned draft minutes (AC-081/AC-082)
    ret_resp = api_client.put(
        "/api/v1.0/hopro/settings/retention/",
        {"default_retention_days": 7, "allow_secretary_override": True},
        format="json",
    )
    assert ret_resp.status_code == 200
    assert RetentionPolicy.get_solo().default_retention_days == 7

    meeting = _setup_meeting(chair_user, secretary_user, participant_user)
    MeetingMinutes.objects.create(meeting=meeting, status=MinutesStatus.DRAFT, content_json={})
    audio = MeetingAudio.objects.create(
        meeting=meeting,
        user=participant_user,
        file_key="hopro/audio/test.ogg",
        delete_at=timezone.now() - timedelta(hours=1),
        status=AudioStatus.ACTIVE,
    )

    # First simulate S3 failure -> logs failure and keeps audio active
    with mock.patch("hopro.tasks.retention.default_storage.delete", side_effect=OSError("S3 down")):
        res_fail = purge_expired_audio()
    assert res_fail["failed"] == 1
    audio.refresh_from_db()
    assert audio.status == AudioStatus.ACTIVE
    assert AudioDeletionAudit.objects.filter(audio_id=audio.id, outcome=DeletionOutcome.FAILED).exists()

    # Next cycle succeeds even while minutes are still unsigned draft
    with mock.patch("hopro.tasks.retention.default_storage.delete", return_value=None):
        res_ok = purge_expired_audio()
    assert res_ok["deleted"] == 1
    audio.refresh_from_db()
    assert audio.status == AudioStatus.DELETED
    assert AudioDeletionAudit.objects.filter(audio_id=audio.id, outcome=DeletionOutcome.DELETED).exists()

    # Audio snippet endpoint returns 410 AUDIO_DELETED (AC-072)
    sec_client = type(api_client)()
    sec_client.force_authenticate(user=secretary_user)
    snip_resp = sec_client.get(f"/api/v1.0/hopro/audio/{audio.id}/snippet/")
    assert snip_resp.status_code == 410
    assert snip_resp.json()["error"]["code"] == "AUDIO_DELETED"
