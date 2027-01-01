"""Folded summary & transcription Celery tasks."""

import asyncio
from typing import Any

from app.ai.summary.service import AsyncSummaryService
from app.workers.celery_app import celery_app


@celery_app.task(name="app.workers.tasks.summary.summarize_transcript")
def summarize_transcript(content: str) -> dict[str, Any]:
    """Summarize meeting transcript content via AsyncSummaryService."""
    service = AsyncSummaryService()
    return asyncio.run(service.summarize_transcript(content))
