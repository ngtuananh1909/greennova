"""Tests for HopRo OpenAPI route coverage, Celery Beat schedule, and mock AI adapters."""

import asyncio

from fastapi.testclient import TestClient

from app.ai.mock_adapters import (
    MockEnrollmentScorer,
    MockLLMReviewAdapter,
    MockMinutesDraftAdapter,
)
from app.ai.protocols import LLMReviewInput
from app.workers.celery_app import celery_app


def test_hopro_routes_registered_in_openapi(client: TestClient) -> None:
    resp = client.get("/api/v1.0/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]

    expected_hopro_paths = {
        "/api/v1.0/hopro/auth/login/",
        "/api/v1.0/hopro/auth/logout/",
        "/api/v1.0/hopro/auth/change-password/",
        "/api/v1.0/hopro/auth/me/",
        "/api/v1.0/hopro/auth/users/",
        "/api/v1.0/hopro/auth/users/{user_id}/",
        "/api/v1.0/hopro/auth/users/{user_id}/reset-password/",
        "/api/v1.0/hopro/auth/me/avatar/",
        "/api/v1.0/hopro/voice/enrollment/sentences/",
        "/api/v1.0/hopro/voice/enrollment/record/",
        "/api/v1.0/hopro/voice/enrollment/complete/",
        "/api/v1.0/hopro/voice/enrollment/consent/",
        "/api/v1.0/hopro/voice/enrollment/status/",
        "/api/v1.0/hopro/voice/profile/",
        "/api/v1.0/hopro/meetings/",
        "/api/v1.0/hopro/meetings/{meeting_id}/",
        "/api/v1.0/hopro/meetings/{meeting_id}/documents/",
        "/api/v1.0/hopro/meetings/{meeting_id}/terms/",
        "/api/v1.0/hopro/meetings/{meeting_id}/terms/{term_id}/",
        "/api/v1.0/hopro/meetings/{meeting_id}/consent/",
        "/api/v1.0/hopro/meetings/{meeting_id}/join/",
        "/api/v1.0/hopro/meetings/{meeting_id}/end/",
        "/api/v1.0/hopro/meetings/{meeting_id}/re-record/",
        "/api/v1.0/hopro/meetings/{meeting_id}/conclusions/",
        "/api/v1.0/hopro/internal/meetings/{meeting_id}/segments/",
        "/api/v1.0/hopro/meetings/{meeting_id}/transcript/",
        "/api/v1.0/hopro/meetings/{meeting_id}/normalize/",
        "/api/v1.0/hopro/meetings/{meeting_id}/review-marked/",
        "/api/v1.0/hopro/me/pending-words/",
        "/api/v1.0/hopro/marked-words/{word_id}/resolve/",
        "/api/v1.0/hopro/meetings/{meeting_id}/minutes/",
        "/api/v1.0/hopro/minutes/",
        "/api/v1.0/hopro/minutes/{minutes_id}/",
        "/api/v1.0/hopro/minutes/{minutes_id}/approve/",
        "/api/v1.0/hopro/minutes/{minutes_id}/sign/",
        "/api/v1.0/hopro/minutes/{minutes_id}/return/",
        "/api/v1.0/hopro/minutes/{minutes_id}/export/",
        "/api/v1.0/hopro/audio/{audio_id}/snippet/",
        "/api/v1.0/hopro/terms/",
        "/api/v1.0/hopro/terms/import-excel/",
        "/api/v1.0/hopro/terms/pending/",
        "/api/v1.0/hopro/terms/pending/{pending_id}/approve/",
        "/api/v1.0/hopro/terms/pending/{pending_id}/reject/",
        "/api/v1.0/hopro/terms/{term_id}/",
        "/api/v1.0/hopro/terms/{term_id}/restore/",
        "/api/v1.0/hopro/units/",
        "/api/v1.0/hopro/units/{unit_id}/",
        "/api/v1.0/hopro/templates/",
        "/api/v1.0/hopro/templates/{template_id}/",
        "/api/v1.0/hopro/templates/{template_id}/activate/",
        "/api/v1.0/hopro/settings/retention/",
        "/api/v1.0/hopro/admin/audio-deletion-logs/",
        "/api/v1.0/hopro/admin/audit-logs/",
        "/api/v1.0/hopro/meetings/{meeting_id}/ask-ai/",
    }
    for path in expected_hopro_paths:
        assert path in paths, f"Missing HopRo OpenAPI path: {path}"


def test_celery_beat_schedule_and_queues() -> None:
    beat = celery_app.conf.beat_schedule
    assert "hopro-hourly-audio-retention-purge" in beat
    assert (
        beat["hopro-hourly-audio-retention-purge"]["task"]
        == "app.workers.tasks.retention.purge_expired_audio"
    )
    assert "hopro-pending-word-escalation-15m" in beat
    assert (
        beat["hopro-pending-word-escalation-15m"]["task"]
        == "app.workers.tasks.escalation.escalate_expired_pending_words"
    )


def test_mock_ai_adapters_deterministic() -> None:
    scorer = MockEnrollmentScorer()
    score = asyncio.run(
        scorer.score_sentence(
            sentence_id=1,
            targets=[{"group_id": 1, "word": "tôi"}],
            audio_bytes=b"RIFF" + (b"\x90" * 64),
        )
    )
    assert score.volume_ok is True
    assert len(score.group_observations) == 1

    reviewer = MockLLMReviewAdapter()
    decisions = asyncio.run(
        reviewer.review_marked_spans(
            "meeting-1",
            [
                LLMReviewInput(
                    span_id="span-1",
                    original_word="biên bán",
                    candidates=["biên bản", "bên bán"],
                    context_text="Thông qua biên bản cuộc họp",
                    meeting_terms=["BSR"],
                )
            ],
        )
    )
    assert len(decisions) == 1
    assert decisions[0].action in {"select", "keep", "guess"}

    drafter = MockMinutesDraftAdapter()
    draft = asyncio.run(
        drafter.draft_minutes(
            meeting_meta={"title": "Họp giao ban", "scheduled_at": "2027-01-01T08:00:00Z"},
            segments=[
                {
                    "id": "s1",
                    "speaker_name": "An",
                    "final_text": "Doanh thu 50 tỷ",
                    "start_ms": 1000,
                }
            ],
            conclusions=[{"content": "Chốt kế hoạch 50 tỷ"}],
        )
    )
    assert draft["title"] == "Họp giao ban"
    assert len(draft["conclusions"]) == 1
