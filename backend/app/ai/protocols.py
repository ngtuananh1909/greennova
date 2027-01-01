"""Typed AI adapter Protocols and shared immutable DTOs for HopRo."""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class GroupObservation:
    """Measured vs merged target counts for one phonetic group in an enrollment sentence."""

    group_id: int
    measured: int
    merged: int


@dataclass(frozen=True)
class EnrollmentScoreResult:
    """Result of scoring one enrollment audio submission."""

    rms_db: float
    volume_ok: bool
    group_observations: list[GroupObservation] = field(default_factory=list)


@dataclass(frozen=True)
class ASRSegmentResult:
    """Result from transcribing one VAD audio chunk."""

    raw_text: str
    nbest: list[str]
    snr_db: float
    start_ms: int
    end_ms: int
    asr_error: bool = False


@dataclass(frozen=True)
class PhoneticCandidateResult:
    """Phonetic scoring decision for a candidate word in a segment."""

    char_start: int
    char_end: int
    original_word: str
    replacement_word: str
    candidates: list[str]
    phonetic_group_id: int
    delta_score: float
    status: str  # changed | uncertain


@dataclass(frozen=True)
class DetectedSpanResult:
    """Merged post-ASR detector hit (D1-D5)."""

    char_start: int
    char_end: int
    span_types: list[str]
    signals: dict[str, Any]
    score: float


@dataclass(frozen=True)
class LLMReviewInput:
    """Bounded context sent to the constrained post-meeting LLM reviewer."""

    span_id: str
    original_word: str
    candidates: list[str]
    context_text: str
    meeting_terms: list[str]


@dataclass(frozen=True)
class LLMReviewDecision:
    """Strict constrained decision returned by LLMReviewAdapter."""

    span_id: str
    action: str  # select | keep | guess
    word: str | None
    rationale: str


@dataclass(frozen=True)
class AskAICitation:
    """Grounded timestamp citation referencing a TranscriptSegment."""

    segment_id: str
    timestamp: str  # "[MM:SS]"
    start_ms: int
    speaker_name: str
    excerpt: str


@dataclass(frozen=True)
class AskAIChunk:
    """Single SSE token/delta chunk emitted by AskAIAdapter."""

    delta: str
    citations: list[AskAICitation] = field(default_factory=list)


@runtime_checkable
class EnrollmentScorerAdapter(Protocol):
    """Interface for scoring enrollment sentences against target phonetic groups."""

    async def score_sentence(
        self,
        sentence_id: int,
        targets: list[dict[str, Any]],
        audio_bytes: bytes,
        mime_type: str = "audio/wav",
    ) -> EnrollmentScoreResult:
        """Analyze spoken audio for target words and return volume + group counts."""


@runtime_checkable
class LiveASRAdapter(Protocol):
    """Interface for real-time ASR chunk transcription."""

    async def transcribe_chunk(
        self,
        audio_pcm: bytes,
        speaker_id: str,
        hotwords: list[str],
    ) -> ASRSegmentResult:
        """Transcribe a 15-20s speech chunk with per-speaker hotwords."""


@runtime_checkable
class PhoneticScorerAdapter(Protocol):
    """Interface for 13-group phonetic merger correction."""

    async def score_segment(
        self,
        text: str,
        group_probabilities: dict[int, float],
        known_terms: set[str],
    ) -> list[PhoneticCandidateResult]:
        """Compute delta scores and decide auto-replace vs uncertain vs ignore."""


@runtime_checkable
class PostASRDetectorAdapter(Protocol):
    """Interface for running D1-D5 detectors and merging overlapping spans."""

    async def detect_spans(
        self,
        text: str,
        nbest: list[str],
        meeting_terms: list[str],
        units: list[str],
    ) -> list[DetectedSpanResult]:
        """Detect special spans and merge overlapping hits."""


@runtime_checkable
class LLMReviewAdapter(Protocol):
    """Interface for constrained post-meeting LLM review of marked spans."""

    async def review_marked_spans(
        self,
        meeting_id: str,
        items: list[LLMReviewInput],
    ) -> list[LLMReviewDecision]:
        """Evaluate marked spans using bounded context and return strict decisions."""


@runtime_checkable
class MinutesDraftAdapter(Protocol):
    """Interface for drafting structured Vietnamese meeting minutes."""

    async def draft_minutes(
        self,
        meeting_meta: dict[str, Any],
        segments: list[dict[str, Any]],
        conclusions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Produce structured minutes JSON preserving conclusion segment links."""


@runtime_checkable
class AskAIAdapter(Protocol):
    """Interface for streaming grounded Q&A responses over meeting transcripts."""

    def stream_answer(
        self,
        *,
        meeting_title: str,
        question: str,
        segments: list[dict[str, Any]],
        conclusions: list[dict[str, Any]],
    ) -> AsyncIterator[AskAIChunk]:
        """Yield incremental answer deltas and grounded `[MM:SS]` citations."""
