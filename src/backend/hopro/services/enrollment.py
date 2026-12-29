"""Adaptive 13-to-39 sentence voice enrollment service (SPEC-E02)."""

import json
from functools import lru_cache
from pathlib import Path

from django.db import transaction

from rest_framework import status

from hopro.ai_adapters import get_enrollment_scorer
from hopro.exceptions import HoproAPIException
from hopro.models import ConsentPurpose, ConsentRecord, VoiceProfileGroup
from hopro.signals import get_or_create_profile

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "enrollment_sentences.json"


@lru_cache(maxsize=1)
def load_enrollment_sentences() -> list[dict]:
    """Load and cache the 39 static enrollment prompt sentences."""
    with FIXTURE_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def get_sentence_by_id(sentence_id: int) -> dict | None:
    """Return sentence dict by integer ID (1..39)."""
    for row in load_enrollment_sentences():
        if row["id"] == sentence_id:
            return row
    return None


def public_sentence_payload(sentence: dict, index: int, total: int) -> dict:
    """Serialize sentence prompt without exposing target words or group IDs."""
    return {
        "sentence_id": sentence["id"],
        "code": sentence["code"],
        "text": sentence["text"],
        "round": sentence["round"],
        "index": index,
        "total": total,
    }


def _round2_sentences_for_groups(group_ids: list[int]) -> list[int]:
    """Return Round 2 sentence IDs (2 per group) for groups showing >= 1 merger."""
    sentences = load_enrollment_sentences()
    selected: list[int] = []
    for gid in sorted(set(group_ids)):
        for row in sentences:
            if row["round"] == 2 and row.get("group_id") == gid:
                selected.append(row["id"])
    return selected[:26]


def get_initial_enrollment_prompt(user) -> dict:
    """Return the current/next enrollment sentence for the user."""
    profile = get_or_create_profile(user)
    state = dict(profile.enrollment_state or {})
    round1_ids = list(range(1, 14))
    completed = list(state.get("completed_ids", []))
    queue = list(state.get("queue_ids", round1_ids))
    if not queue:
        queue = round1_ids

    remaining = [sid for sid in queue if sid not in completed]
    if not remaining:
        return {
            "completed": True,
            "next_sentence": None,
            "progress": {"completed": len(completed), "total": len(queue), "round": state.get("round", 1)},
        }

    next_id = remaining[0]
    sentence = get_sentence_by_id(next_id)
    idx = len(completed) + 1
    return {
        "completed": False,
        "next_sentence": public_sentence_payload(sentence, index=idx, total=len(queue)),
        "progress": {"completed": len(completed), "total": len(queue), "round": sentence["round"]},
    }


def submit_enrollment_sentence(
    user,
    sentence_id: int,
    audio_bytes: bytes,
    mime_type: str = "audio/wav",
) -> dict:
    """Score one enrollment recording, update Bayesian probabilities, and advance queue."""
    has_consent = ConsentRecord.objects.filter(
        user=user,
        purpose=ConsentPurpose.VOICE_PROFILE,
        withdrawn_at__isnull=True,
    ).exists()
    if not has_consent:
        raise HoproAPIException(
            code="CONSENT_REQUIRED",
            message="Active voice profile consent is required before enrollment.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    sentence = get_sentence_by_id(sentence_id)
    if sentence is None:
        raise HoproAPIException(
            code="INVALID_SENTENCE_ID",
            message="Enrollment sentence ID not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    scorer = get_enrollment_scorer()
    score_result = scorer.score_sentence(
        sentence_id=sentence_id,
        targets=sentence["targets"],
        audio_bytes=audio_bytes,
        mime_type=mime_type,
    )
    if not score_result.volume_ok:
        raise HoproAPIException(
            code="AUDIO_TOO_QUIET",
            message="Tiếng quá nhỏ. Vui lòng đọc to và rõ hơn.",
            status_code=status.HTTP_400_BAD_REQUEST,
            details={"rms_db": round(score_result.rms_db, 2)},
        )

    with transaction.atomic():
        profile = get_or_create_profile(user)
        state = dict(profile.enrollment_state or {})
        completed_ids: list[int] = list(state.get("completed_ids", []))
        queue_ids: list[int] = list(state.get("queue_ids", list(range(1, 14))))

        # Reset session cleanly if starting fresh at sentence 1
        if sentence_id == 1 and 1 in completed_ids:
            completed_ids = []
            queue_ids = list(range(1, 14))
            VoiceProfileGroup.objects.filter(user=user).delete()

        for obs in score_result.group_observations:
            group_row, _ = VoiceProfileGroup.objects.get_or_create(
                user=user,
                group_id=obs.group_id,
                defaults={"merged_count": 0, "measured_count": 0},
            )
            group_row.measured_count += obs.measured
            group_row.merged_count += obs.merged
            group_row.save()

        if sentence_id not in completed_ids:
            completed_ids.append(sentence_id)
        if sentence_id not in queue_ids:
            queue_ids.append(sentence_id)

        # Transition from Round 1 -> adaptive Round 2 once all 13 Round 1 sentences are done
        if sentence["round"] == 1 and all(sid in completed_ids for sid in range(1, 14)):
            merged_groups = list(
                VoiceProfileGroup.objects.filter(user=user, merged_count__gte=1)
                .values_list("group_id", flat=True)
            )
            round2_ids = _round2_sentences_for_groups(merged_groups)
            for rid in round2_ids:
                if rid not in queue_ids:
                    queue_ids.append(rid)
            # Enforce hard 39-sentence cap
            queue_ids = queue_ids[:39]

        remaining = [sid for sid in queue_ids if sid not in completed_ids]
        next_sentence = None
        current_round = sentence["round"]
        if remaining:
            next_row = get_sentence_by_id(remaining[0])
            current_round = next_row["round"]
            next_sentence = public_sentence_payload(
                next_row,
                index=len(completed_ids) + 1,
                total=len(queue_ids),
            )

        profile.enrollment_state = {
            "completed_ids": completed_ids,
            "queue_ids": queue_ids,
            "round": current_round,
            "completed": len(remaining) == 0,
        }
        profile.save(update_fields=["enrollment_state", "updated_at"])

    return {
        "sentence_id": sentence_id,
        "volume_ok": True,
        "next_sentence": next_sentence,
        "progress": {
            "completed": len(completed_ids),
            "total": len(queue_ids),
            "round": current_round,
        },
    }
