"""HopRo Ask AI SSE endpoint grounded on meeting transcript & conclusions."""

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.live_adapters import get_ask_ai_adapter
from app.core.config import Settings, get_settings
from app.core.deps import get_db, verify_csrf
from app.core.hopro_deps import (
    check_meeting_content_access,
    get_hopro_user,
    resolve_meeting_by_ref,
)
from app.models.core import User
from app.models.hopro import MeetingConclusion, TranscriptSegment
from app.services.hopro_audit import log_hopro_event

router = APIRouter(tags=["hopro-ask-ai"])


class AskAIRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def format_sse_data(payload: dict[str, Any]) -> str:
    """Format an SSE `data:` frame."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.post(
    "/meetings/{meeting_id}/ask-ai/",
    dependencies=[Depends(verify_csrf)],
)
async def ask_ai_about_meeting(
    meeting_id: str,
    payload: AskAIRequest,
    user: User = Depends(get_hopro_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Stream timestamp-cited answers grounded strictly on meeting transcript segments."""
    meeting = await resolve_meeting_by_ref(db, meeting_id)
    await check_meeting_content_access(db, user, meeting)

    segments = (
        await db.execute(
            select(TranscriptSegment)
            .where(TranscriptSegment.meeting_id == meeting.id)
            .order_by(TranscriptSegment.start_ms, TranscriptSegment.sequence)
        )
    ).scalars().all()
    conclusions = (
        await db.execute(
            select(MeetingConclusion)
            .where(MeetingConclusion.meeting_id == meeting.id)
            .order_by(MeetingConclusion.order_index, MeetingConclusion.created_at)
        )
    ).scalars().all()

    user_ids = {s.speaker_id for s in segments if s.speaker_id}
    users: dict[Any, User] = {}
    if user_ids:
        users = {
            u.id: u
            for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all()
        }

    seg_dicts = [
        {
            "id": str(s.id),
            "start_ms": s.start_ms,
            "speaker_name": (
                (users[s.speaker_id].full_name or str(s.speaker_id))
                if s.speaker_id and s.speaker_id in users
                else "Thành viên"
            ),
            "final_text": s.final_text,
        }
        for s in segments
    ]
    conc_dicts = [{"id": str(c.id), "content": c.content} for c in conclusions]

    await log_hopro_event(
        db,
        "meeting.ask_ai_queried",
        actor_user_id=user.id,
        target_type="meeting",
        target_id=meeting.id,
        commit=True,
        segment_count=len(seg_dicts),
    )

    adapter = get_ask_ai_adapter(settings)

    async def event_stream() -> AsyncIterator[str]:
        async for chunk in adapter.stream_answer(
            meeting_title=meeting.title,
            question=payload.question.strip(),
            segments=seg_dicts,
            conclusions=conc_dicts,
        ):
            frame = {
                "delta": chunk.delta,
                "citations": [
                    {
                        "segment_id": c.segment_id,
                        "timestamp": c.timestamp,
                        "start_ms": c.start_ms,
                        "speaker_name": c.speaker_name,
                        "excerpt": c.excerpt,
                    }
                    for c in chunk.citations
                ],
            }
            yield format_sse_data(frame)
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
