"""Tests for E03, E04 & E05: Meetings, Term Expansion, Consent Gate, E2EE & Live WS."""

from datetime import timedelta

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

import pytest

from core.models import EncryptionMode

from hopro.models import (
    HoproMeeting,
    MeetingStatus,
    TerminologyEntry,
    VoiceProfileGroup,
)
from hopro.tests.conftest import make_docx_bytes

pytestmark = pytest.mark.django_db


def test_meeting_creation_document_upload_and_join_expansion(
    api_client, chair_user, secretary_user, participant_user
):
    """AC-023/AC-025/AC-026/AC-029: Chair creates meeting, uploads doc, p>=0.6 expands in-memory."""
    TerminologyEntry.objects.create(
        category="letter_acronym",
        canonical_text="RFCC",
        vi_readings=["e-rờ ép xê xê"],
        en_readings=["a ép xi xi"],
    )
    # Give participant Group 13 probability >= 0.6
    VoiceProfileGroup.objects.create(
        user=participant_user,
        group_id=13,
        merged_count=5,
        measured_count=5,
    )

    api_client.force_authenticate(user=chair_user)
    create_resp = api_client.post(
        "/api/v1.0/hopro/meetings/",
        {
            "title": "Họp kỹ thuật phân xưởng RFCC",
            "mode": "in_room",
            "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "chair_id": str(chair_user.id),
            "secretary_id": str(secretary_user.id),
            "participant_ids": [str(participant_user.id)],
        },
        format="json",
    )
    assert create_resp.status_code == 201
    meeting_id = create_resp.json()["id"]

    # Invalid file extension rejected
    bad_file = SimpleUploadedFile("malware.exe", b"MZ1234", content_type="application/octet-stream")
    bad_resp = api_client.post(
        f"/api/v1.0/hopro/meetings/{meeting_id}/documents/",
        {"file": bad_file},
        format="multipart",
    )
    assert bad_resp.status_code == 400
    assert bad_resp.json()["error"]["code"] == "INVALID_FILE_TYPE_OR_SIZE"

    # Valid .docx extracts RFCC
    docx_file = SimpleUploadedFile(
        "agenda.docx",
        make_docx_bytes("Kế hoạch bảo dưỡng phân xưởng RFCC và CDU."),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
    doc_resp = api_client.post(
        f"/api/v1.0/hopro/meetings/{meeting_id}/documents/",
        {"file": docx_file},
        format="multipart",
    )
    assert doc_resp.status_code == 201
    canonicals = [t["canonical_text"] for t in doc_resp.json()["extracted_terms"]]
    assert "RFCC" in canonicals

    # Participant cannot join without recording consent (AC-032)
    part_client = type(api_client)()
    part_client.force_authenticate(user=participant_user)
    blocked_join = part_client.post(
        f"/api/v1.0/hopro/meetings/{meeting_id}/join/",
        {"device_type": "mobile"},
        format="json",
    )
    assert blocked_join.status_code == 403
    assert blocked_join.json()["error"]["code"] == "RECORDING_CONSENT_REQUIRED"

    # Grant consent -> join expands "e-rờ ếp xê xê" in-memory without mutating thuat_ngu
    part_client.post(
        f"/api/v1.0/hopro/meetings/{meeting_id}/consent/",
        {"granted": True, "consent_version": "v1.0"},
        format="json",
    )
    join_resp = part_client.post(
        f"/api/v1.0/hopro/meetings/{meeting_id}/join/",
        {"device_type": "mobile"},
        format="json",
    )
    assert join_resp.status_code == 200
    rfcc_term = next(
        t for t in join_resp.json()["expanded_terms"] if t["canonical_text"] == "RFCC"
    )
    assert "e-rờ ếp xê xê" in rfcc_term["expanded_readings"]
    # Global dictionary remains untouched
    global_rfcc = TerminologyEntry.objects.get(canonical_text="RFCC")
    assert "e-rờ ếp xê xê" not in global_rfcc.vi_readings


def test_e2ee_guard_and_live_segment_ingest_and_conclusions(
    api_client, chair_user, secretary_user, participant_user
):
    """AC-034/AC-037/AC-039/AC-049: E2EE 409, Secretary lifecycle, raw live numbers, conclusion link."""
    api_client.force_authenticate(user=secretary_user)
    meeting_resp = api_client.post(
        "/api/v1.0/hopro/meetings/",
        {
            "title": "Họp vận hành",
            "mode": "hybrid",
            "scheduled_at": (timezone.now() + timedelta(hours=1)).isoformat(),
            "chair_id": str(chair_user.id),
            "secretary_id": str(secretary_user.id),
            "participant_ids": [str(participant_user.id)],
        },
        format="json",
    )
    meeting_id = meeting_resp.json()["id"]
    meeting = HoproMeeting.objects.get(id=meeting_id)

    # Chair cannot start recording (403)
    chair_client = type(api_client)()
    chair_client.force_authenticate(user=chair_user)
    assert chair_client.post(f"/api/v1.0/hopro/meetings/{meeting_id}/start/").status_code == 403

    # Start / pause / resume
    assert api_client.post(f"/api/v1.0/hopro/meetings/{meeting_id}/start/").status_code == 200
    assert api_client.post(f"/api/v1.0/hopro/meetings/{meeting_id}/pause/").status_code == 200
    assert api_client.post(f"/api/v1.0/hopro/meetings/{meeting_id}/resume/").status_code == 200

    # Internal ingest preserves raw spoken numbers live
    ingest_resp = api_client.post(
        f"/api/v1.0/hopro/internal/meetings/{meeting_id}/segments/",
        {
            "speaker_id": str(participant_user.id),
            "start_ms": 1000,
            "end_ms": 5000,
            "raw_text": "Công suất đạt chín mươi lăm phần trăm.",
            "final_text": "Công suất đạt chín mươi lăm phần trăm.",
            "nbest_hypotheses": ["Công suất đạt chín mươi lăm phần trăm."],
        },
        format="json",
        HTTP_X_HOPRO_INTERNAL_TOKEN=settings.HOPRO_INTERNAL_API_TOKEN,
    )
    assert ingest_resp.status_code == 201
    seg_id = ingest_resp.json()["id"]
    assert "chín mươi lăm phần trăm" in ingest_resp.json()["final_text"]

    # Secretary marks conclusion linked to segment
    conc_resp = api_client.post(
        f"/api/v1.0/hopro/segments/{seg_id}/conclusion/",
        {"content": "Duy trì công suất 95%.", "due_date": "2027-01-20"},
        format="json",
    )
    assert conc_resp.status_code == 201
    assert conc_resp.json()["source_segment_ids"] == [seg_id]

    # E2EE room blocks HopRo join/start with 409 E2EE_INCOMPATIBLE
    meeting.room.encryption_mode = EncryptionMode.BASIC
    meeting.room.save(update_fields=["encryption_mode"])
    meeting.status = MeetingStatus.SCHEDULED
    meeting.save(update_fields=["status"])
    assert api_client.post(f"/api/v1.0/hopro/meetings/{meeting_id}/start/").status_code == 409
