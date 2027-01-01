"""Pydantic v2 DTOs for folded summary/transcription tasks."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RecordingMetadataIn(BaseModel):
    """Metadata attached to a recording transcription job."""

    model_config = ConfigDict(hide_input_in_errors=True)

    cloud_storage_url: str
    started_at: datetime
    ended_at: datetime


class TranscribeTaskIn(BaseModel):
    """Input payload for async transcription task."""

    user_sub: str
    user_email: EmailStr | None = None
    cloud_storage_url: str
    language: str = "vi"
    context_language: str | None = None
    metadata: RecordingMetadataIn | None = None


class SummarizeTaskIn(BaseModel):
    """Input payload for async summarization task."""

    user_sub: str
    user_email: EmailStr | None = None
    content: str = Field(min_length=1)
