"""Tests for E02: Voice Consent, 13-Group Adaptive Enrollment & Immediate Deletion."""

from django.core.files.uploadedfile import SimpleUploadedFile

import pytest

from hopro.models import ConsentPurpose, ConsentRecord, VoiceProfileGroup
from hopro.tests.conftest import make_wav_bytes

pytestmark = pytest.mark.django_db


def test_enrollment_requires_consent_and_rejects_quiet_audio(api_client, participant_user):
    """AC-014/AC-016: Consent gate 403 and low-RMS 400 AUDIO_TOO_QUIET."""
    api_client.force_authenticate(user=participant_user)
    quiet_file = SimpleUploadedFile("quiet.wav", make_wav_bytes(amplitude=0), content_type="audio/wav")

    # Without consent -> 403
    resp_no_consent = api_client.post(
        "/api/v1.0/hopro/enroll/sentences/1/",
        {"audio": quiet_file},
        format="multipart",
    )
    assert resp_no_consent.status_code == 403
    assert resp_no_consent.json()["error"]["code"] == "CONSENT_REQUIRED"

    # Grant voice_profile consent
    consent_resp = api_client.post(
        "/api/v1.0/hopro/me/consents/",
        {"purpose": "voice_profile", "granted": True, "consent_version": "v1.0"},
        format="json",
    )
    assert consent_resp.status_code == 201

    # Too quiet -> 400 AUDIO_TOO_QUIET
    quiet_file2 = SimpleUploadedFile("quiet2.wav", make_wav_bytes(amplitude=0), content_type="audio/wav")
    resp_quiet = api_client.post(
        "/api/v1.0/hopro/enroll/sentences/1/",
        {"audio": quiet_file2},
        format="multipart",
    )
    assert resp_quiet.status_code == 400
    assert resp_quiet.json()["error"]["code"] == "AUDIO_TOO_QUIET"


def test_adaptive_round1_to_round2_and_hard_deletion(api_client, participant_user):
    """AC-017/AC-018/AC-019: Round 1->2 expansion (<=39), Bayesian p formula, hard deletion."""
    api_client.force_authenticate(user=participant_user)
    api_client.post(
        "/api/v1.0/hopro/me/consents/",
        {"purpose": "voice_profile", "granted": True, "consent_version": "v1.0"},
        format="json",
    )

    next_resp = api_client.get("/api/v1.0/hopro/enroll/next/")
    assert next_resp.status_code == 200
    # Target words must never be exposed in API response
    assert "targets" not in next_resp.json()["next_sentence"]
    assert "group_id" not in next_resp.json()["next_sentence"]

    # Complete all 13 Round 1 sentences with MERGE marker -> triggers Round 2 up to 39 total
    last_resp = None
    for sid in range(1, 14):
        wav = SimpleUploadedFile(
            f"s{sid}.wav",
            make_wav_bytes(amplitude=9000, marker=b"MERGE"),
            content_type="audio/wav",
        )
        last_resp = api_client.post(
            f"/api/v1.0/hopro/enroll/sentences/{sid}/",
            {"audio": wav},
            format="multipart",
        )
        assert last_resp.status_code == 200

    progress = last_resp.json()["progress"]
    assert progress["total"] == 39
    assert last_resp.json()["next_sentence"]["round"] == 2

    # Check Bayesian probability formula: (2 + 0.5) / (2 + 1) = 2.5 / 3 = 0.8333...
    g1 = VoiceProfileGroup.objects.get(user=participant_user, group_id=1)
    assert g1.measured_count == 2
    assert g1.merged_count == 2
    assert abs(g1.probability - (2.5 / 3.0)) < 1e-6

    # Immediate hard deletion + consent withdrawal audit
    del_resp = api_client.delete("/api/v1.0/hopro/me/voice-profile/")
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    assert VoiceProfileGroup.objects.filter(user=participant_user).count() == 0
    assert (
        ConsentRecord.objects.filter(
            user=participant_user,
            purpose=ConsentPurpose.VOICE_PROFILE,
            withdrawn_at__isnull=True,
        ).count()
        == 0
    )
