"""HopRo voice consent, 13-group adaptive enrollment, and self-only voice profile."""

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.live_adapters import get_enrollment_scorer
from app.core.config import Settings, get_settings
from app.core.deps import get_db, verify_csrf
from app.core.exceptions import HoproAPIException
from app.core.hopro_deps import get_hopro_user, get_or_create_profile
from app.models.core import User
from app.models.hopro import ConsentPurpose, ConsentRecord, VoiceProfileGroup
from app.services.hopro_audit import log_hopro_event
from app.services.hopro_constants import PHONETIC_GROUPS
from app.services.hopro_domain import (
    get_sentence_by_id,
    public_sentence_payload,
    round2_sentences_for_groups,
)

router = APIRouter(tags=["hopro-voice"])


class ConsentIn(BaseModel):
    purpose: ConsentPurpose
    granted: bool
    consent_version: str = Field(default="v1.0", max_length=64)


def _recompute_prob(merged_count: int, measured_count: int) -> float:
    return (merged_count + 0.5) / (measured_count + 1)


@router.post(
    "/me/consents/",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(verify_csrf)],
)
async def record_consent(
    payload: ConsentIn,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Record or withdraw voice_profile / model_improvement consent."""
    if payload.purpose not in (
        ConsentPurpose.VOICE_PROFILE,
        ConsentPurpose.MODEL_IMPROVEMENT,
    ):
        raise HoproAPIException(
            code="INVALID_CONSENT_PURPOSE",
            message="Invalid consent purpose.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    now = datetime.now(UTC)
    text_hash = hashlib.sha256(
        f"{payload.purpose.value}:{payload.consent_version}".encode()
    ).hexdigest()

    if payload.granted:
        record = ConsentRecord(
            user_id=user.id,
            purpose=payload.purpose.value,
            consent_version=payload.consent_version,
            consent_text_hash=text_hash,
            granted_at=now,
            client_meta={"source": "hopro_web"},
        )
        db.add(record)
        await db.flush()
        await log_hopro_event(
            db,
            "consent.granted",
            actor_user_id=user.id,
            target_type="consent",
            target_id=record.id,
            commit=True,
            purpose=payload.purpose.value,
        )
        return {
            "id": str(record.id),
            "purpose": record.purpose,
            "consent_version": record.consent_version,
            "granted_at": record.granted_at.isoformat(),
        }

    await db.execute(
        update(ConsentRecord)
        .where(
            ConsentRecord.user_id == user.id,
            ConsentRecord.purpose == payload.purpose.value,
            ConsentRecord.withdrawn_at.is_(None),
        )
        .values(withdrawn_at=now)
    )
    record = ConsentRecord(
        user_id=user.id,
        purpose=payload.purpose.value,
        consent_version=payload.consent_version,
        consent_text_hash=text_hash,
        granted_at=now,
        withdrawn_at=now,
        client_meta={"source": "hopro_web", "declined": True},
    )
    db.add(record)
    await db.flush()
    await log_hopro_event(
        db,
        "consent.declined",
        actor_user_id=user.id,
        target_type="consent",
        target_id=record.id,
        commit=True,
        purpose=payload.purpose.value,
    )
    return {
        "id": str(record.id),
        "purpose": record.purpose,
        "granted_at": record.granted_at.isoformat(),
        "withdrawn_at": record.withdrawn_at.isoformat() if record.withdrawn_at else None,
    }


@router.get("/enroll/next/")
async def enroll_next(
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Fetch next uncompleted enrollment sentence without exposing target hints."""
    has_consent = (
        await db.execute(
            select(ConsentRecord.id).where(
                ConsentRecord.user_id == user.id,
                ConsentRecord.purpose == ConsentPurpose.VOICE_PROFILE.value,
                ConsentRecord.withdrawn_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if has_consent is None:
        raise HoproAPIException(
            code="CONSENT_REQUIRED",
            message="Voice profile consent is required before enrollment.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    profile = await get_or_create_profile(db, user)
    state = dict(profile.enrollment_state or {})
    round1_ids = list(range(1, 14))
    completed = list(state.get("completed_ids", []))
    queue = list(state.get("queue_ids", round1_ids)) or round1_ids
    remaining = [sid for sid in queue if sid not in completed]
    if not remaining:
        return {
            "completed": True,
            "next_sentence": None,
            "progress": {
                "completed": len(completed),
                "total": len(queue),
                "round": state.get("round", 1),
            },
        }

    sentence = get_sentence_by_id(remaining[0])
    assert sentence is not None  # noqa: S101
    return {
        "completed": False,
        "next_sentence": public_sentence_payload(
            sentence, index=len(completed) + 1, total=len(queue)
        ),
        "progress": {
            "completed": len(completed),
            "total": len(queue),
            "round": sentence["round"],
        },
    }


async def _apply_enrollment_observations(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    sentence: dict[str, Any],
    observations: list[Any],
    profile: Any,
) -> tuple[list[int], list[int], int, dict[str, Any] | None]:
    state = dict(profile.enrollment_state or {})
    completed_ids: list[int] = list(state.get("completed_ids", []))
    queue_ids: list[int] = list(state.get("queue_ids", list(range(1, 14))))
    sentence_id = int(sentence["id"])

    if sentence_id == 1 and 1 in completed_ids:
        completed_ids = []
        queue_ids = list(range(1, 14))
        await db.execute(delete(VoiceProfileGroup).where(VoiceProfileGroup.user_id == user_id))

    for obs in observations:
        grp = (
            await db.execute(
                select(VoiceProfileGroup).where(
                    VoiceProfileGroup.user_id == user_id,
                    VoiceProfileGroup.group_id == obs.group_id,
                )
            )
        ).scalar_one_or_none()
        if grp is None:
            grp = VoiceProfileGroup(
                user_id=user_id,
                group_id=obs.group_id,
                merged_count=0,
                measured_count=0,
            )
            db.add(grp)
        grp.measured_count += obs.measured
        grp.merged_count += obs.merged
        grp.probability = _recompute_prob(grp.merged_count, grp.measured_count)

    await db.flush()
    if sentence_id not in completed_ids:
        completed_ids.append(sentence_id)
    if sentence_id not in queue_ids:
        queue_ids.append(sentence_id)

    if sentence["round"] == 1 and all(sid in completed_ids for sid in range(1, 14)):
        merged_groups = list(
            (
                await db.execute(
                    select(VoiceProfileGroup.group_id).where(
                        VoiceProfileGroup.user_id == user_id,
                        VoiceProfileGroup.merged_count >= 1,
                    )
                )
            )
            .scalars()
            .all()
        )
        for rid in round2_sentences_for_groups(merged_groups):
            if rid not in queue_ids:
                queue_ids.append(rid)
        queue_ids = queue_ids[:39]

    remaining = [sid for sid in queue_ids if sid not in completed_ids]
    next_sentence = None
    current_round = int(sentence["round"])
    if remaining:
        next_row = get_sentence_by_id(remaining[0])
        assert next_row is not None  # noqa: S101
        current_round = int(next_row["round"])
        next_sentence = public_sentence_payload(
            next_row, index=len(completed_ids) + 1, total=len(queue_ids)
        )

    profile.enrollment_state = {
        "completed_ids": completed_ids,
        "queue_ids": queue_ids,
        "round": current_round,
        "completed": len(remaining) == 0,
    }
    return completed_ids, queue_ids, current_round, next_sentence


@router.post("/enroll/sentences/{sentence_id}/", dependencies=[Depends(verify_csrf)])
async def submit_enrollment_sentence(
    sentence_id: int,
    audio: UploadFile | None = File(default=None),
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Score one enrollment recording and advance adaptive Round 1 -> Round 2 queue."""
    has_consent = (
        await db.execute(
            select(ConsentRecord.id).where(
                ConsentRecord.user_id == user.id,
                ConsentRecord.purpose == ConsentPurpose.VOICE_PROFILE.value,
                ConsentRecord.withdrawn_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if has_consent is None:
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
    if audio is None:
        raise HoproAPIException(
            code="AUDIO_REQUIRED",
            message="Audio recording file is required.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    audio_bytes = await audio.read()
    mime_type = audio.content_type or "audio/wav"
    scorer = get_enrollment_scorer(settings)
    score_result = await scorer.score_sentence(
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

    profile = await get_or_create_profile(db, user)
    completed_ids, queue_ids, current_round, next_sentence = await _apply_enrollment_observations(
        db,
        user_id=user.id,
        sentence=sentence,
        observations=score_result.group_observations,
        profile=profile,
    )
    await db.commit()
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


@router.get("/me/voice-profile/")
async def get_voice_profile(
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Self-only inspection of the 13-group phonetic voice profile."""
    rows = (
        (await db.execute(select(VoiceProfileGroup).where(VoiceProfileGroup.user_id == user.id)))
        .scalars()
        .all()
    )
    by_gid = {row.group_id: row for row in rows}
    groups_payload = []
    for gid in range(1, 14):
        meta = PHONETIC_GROUPS[gid]
        row = by_gid.get(gid)
        groups_payload.append(
            {
                "group_id": gid,
                "name": meta["name"],
                "examples": meta["examples"],
                "merged_count": row.merged_count if row else 0,
                "measured_count": row.measured_count if row else 0,
                "probability": round(row.probability, 4) if row else 0.5,
            }
        )
    return {"enrolled": len(by_gid) > 0, "groups": groups_payload}


@router.delete("/me/voice-profile/", dependencies=[Depends(verify_csrf)])
async def delete_voice_profile(
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Immediately delete user's 13-group voice profile and withdraw consent."""
    now = datetime.now(UTC)
    del_res = await db.execute(
        delete(VoiceProfileGroup).where(VoiceProfileGroup.user_id == user.id)
    )
    await db.execute(
        update(ConsentRecord)
        .where(
            ConsentRecord.user_id == user.id,
            ConsentRecord.purpose == ConsentPurpose.VOICE_PROFILE.value,
            ConsentRecord.withdrawn_at.is_(None),
        )
        .values(withdrawn_at=now)
    )
    profile = await get_or_create_profile(db, user)
    profile.enrollment_state = {}
    await log_hopro_event(
        db,
        "voice_profile.deleted",
        actor_user_id=user.id,
        target_type="voice_profile",
        target_id=user.id,
        commit=True,
        deleted_rows=int(del_res.rowcount or 0),
    )
    return {"deleted": True, "withdrawn_at": now.isoformat()}
