"""Pluggable AI/LLM adapter interfaces (HOPRO_AI_MODE=mock|live) for HopRo."""

import hashlib
import io
import json
import math
import struct
import wave
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from django.conf import settings

import requests
from rest_framework import status

from hopro.exceptions import HoproAPIException


def get_ai_mode() -> str:
    """Return active AI mode ('mock' or 'live') from Django settings."""
    mode = getattr(settings, "HOPRO_AI_MODE", "mock")
    return str(mode).strip().lower() or "mock"


@dataclass(frozen=True)
class GroupObservation:
    """Measured vs merged target counts for one phonetic group in a sentence."""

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
    signals: dict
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


@runtime_checkable
class EnrollmentScorerAdapter(Protocol):
    """Interface for scoring enrollment sentences against target phonetic groups."""

    def score_sentence(
        self,
        sentence_id: int,
        targets: list[dict],
        audio_bytes: bytes,
        mime_type: str = "audio/wav",
    ) -> EnrollmentScoreResult:
        """Analyze spoken audio for target words and return volume + group counts."""


@runtime_checkable
class LiveASRAdapter(Protocol):
    """Interface for real-time ASR chunk transcription."""

    def transcribe_chunk(
        self,
        audio_pcm: bytes,
        speaker_id: str,
        hotwords: list[str],
    ) -> ASRSegmentResult:
        """Transcribe a 15-20s speech chunk with per-speaker hotwords."""


@runtime_checkable
class PhoneticScorerAdapter(Protocol):
    """Interface for 13-group phonetic merger correction."""

    def score_segment(
        self,
        text: str,
        group_probabilities: dict[int, float],
        known_terms: set[str],
    ) -> list[PhoneticCandidateResult]:
        """Compute delta scores and decide auto-replace vs uncertain vs ignore."""


@runtime_checkable
class PostASRDetectorAdapter(Protocol):
    """Interface for running D1-D5 detectors and merging overlapping spans."""

    def detect_spans(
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

    def review_marked_spans(
        self,
        meeting_id: str,
        items: list[LLMReviewInput],
    ) -> list[LLMReviewDecision]:
        """Evaluate marked spans using bounded context and return strict decisions."""


@runtime_checkable
class MinutesDraftAdapter(Protocol):
    """Interface for drafting structured Vietnamese meeting minutes."""

    def draft_minutes(
        self,
        meeting_meta: dict,
        segments: list[dict],
        conclusions: list[dict],
    ) -> dict:
        """Produce structured minutes JSON preserving conclusion segment links."""


def compute_audio_rms_db(audio_bytes: bytes) -> float:
    """Compute RMS level in dBFS from WAV PCM or raw byte buffer."""
    if not audio_bytes:
        return -96.0

    # Parse standard RIFF/WAV 16-bit PCM frames when present
    if audio_bytes[:4] == b"RIFF" and len(audio_bytes) >= 44:
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wav_file:
                sample_width = wav_file.getsampwidth()
                frames = wav_file.readframes(wav_file.getnframes())
                if sample_width == 2 and len(frames) >= 2:
                    count = len(frames) // 2
                    samples = struct.unpack(f"<{count}h", frames[: count * 2])
                    mean_sq = sum(s * s for s in samples) / max(1, count)
                    rms = math.sqrt(mean_sq) / 32768.0
                    return -96.0 if rms <= 1e-5 else 20.0 * math.log10(rms)
        except (wave.Error, struct.error, EOFError):
            pass

    # Fallback energy measure for raw PCM / WebM / OGG payloads
    if len(audio_bytes) >= 2 and all(b == 0 for b in audio_bytes[: min(len(audio_bytes), 256)]):
        if not any(audio_bytes):
            return -96.0

    centered = [(b - 128) / 128.0 for b in audio_bytes[:4096]]
    mean_sq = sum(val * val for val in centered) / max(1, len(centered))
    rms = math.sqrt(mean_sq)
    return -96.0 if rms <= 1e-5 else 20.0 * math.log10(rms)


class MockEnrollmentScorer:
    """Deterministic enrollment scorer supporting realistic Round 1 -> Round 2 tests."""

    MIN_RMS_DB = -45.0

    def score_sentence(
        self,
        sentence_id: int,
        targets: list[dict],
        audio_bytes: bytes,
        mime_type: str = "audio/wav",  # noqa: ARG002
    ) -> EnrollmentScoreResult:
        rms_db = compute_audio_rms_db(audio_bytes)
        if rms_db < self.MIN_RMS_DB:
            return EnrollmentScoreResult(rms_db=rms_db, volume_ok=False)

        force_merge = b"MERGE" in audio_bytes
        force_clean = b"CLEAN" in audio_bytes
        digest = hashlib.sha256(f"{sentence_id}:".encode() + audio_bytes[:64]).digest()

        per_group: dict[int, list[int]] = {}
        for idx, target in enumerate(targets):
            group_id = int(target["group_id"])
            counts = per_group.setdefault(group_id, [0, 0])
            counts[0] += 1
            if force_clean:
                is_merged = False
            elif force_merge:
                is_merged = True
            else:
                # Deterministic realistic merger signal (~1/3 of targets in mock audio)
                is_merged = (digest[idx % len(digest)] % 3) == 0
            if is_merged:
                counts[1] += 1

        observations = [
            GroupObservation(group_id=gid, measured=vals[0], merged=vals[1])
            for gid, vals in sorted(per_group.items())
        ]
        return EnrollmentScoreResult(
            rms_db=rms_db,
            volume_ok=True,
            group_observations=observations,
        )


class LiveEnrollmentScorer:
    """HTTP adapter calling the live forced-alignment / Gipformer enrollment service."""

    def __init__(self, endpoint: str):
        self.endpoint = endpoint.rstrip("/")

    def score_sentence(
        self,
        sentence_id: int,
        targets: list[dict],
        audio_bytes: bytes,
        mime_type: str = "audio/wav",
    ) -> EnrollmentScoreResult:
        resp = requests.post(
            f"{self.endpoint}/score-enrollment",
            files={"audio": ("enrollment.wav", audio_bytes, mime_type)},
            data={"sentence_id": str(sentence_id), "targets": json.dumps(targets)},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        return EnrollmentScoreResult(
            rms_db=float(data.get("rms_db", -20.0)),
            volume_ok=bool(data.get("volume_ok", True)),
            group_observations=[
                GroupObservation(
                    group_id=int(item["group_id"]),
                    measured=int(item["measured"]),
                    merged=int(item["merged"]),
                )
                for item in data.get("group_observations", [])
            ],
        )


class MockLiveASRAdapter:
    """Deterministic mock ASR returning BSR meeting fixtures and 8-best hypotheses."""

    FIXTURES = [
        (
            "Phân xưởng e-rờ ép xê xê đạt chín mươi lăm phần trăm công suất.",
            [
                "Phân xưởng e-rờ ép xê xê đạt chín mươi lăm phần trăm công suất.",
                "Phân xưởng RFCC đạt chín mươi lăm phần trăm công suất.",
            ],
        ),
        (
            "Họp cúi tháng bàn về kế hoạch sắt đao phân xưởng.",
            [
                "Họp cúi tháng bàn về kế hoạch sắt đao phân xưởng.",
                "Họp cuối tháng bàn về kế hoạch shutdown phân xưởng.",
            ],
        ),
        (
            "Chi phí dự kiến hai tỷ tám và áp suất mười hai phẩy năm bar.",
            [
                "Chi phí dự kiến hai tỷ tám và áp suất mười hai phẩy năm bar.",
            ],
        ),
    ]

    def transcribe_chunk(
        self,
        audio_pcm: bytes,
        speaker_id: str,
        hotwords: list[str],  # noqa: ARG002
    ) -> ASRSegmentResult:
        idx = sum(audio_pcm[:16]) % len(self.FIXTURES) if audio_pcm else 0
        raw_text, nbest = self.FIXTURES[idx]
        return ASRSegmentResult(
            raw_text=raw_text,
            nbest=nbest[:8],
            snr_db=24.5,
            start_ms=0,
            end_ms=4500,
            asr_error=False,
        )


class MockPhoneticScorerAdapter:
    """Deterministic phonetic scorer implementing Δ = [ln P(S1)-ln P(S0)] + λ ln p."""

    LAMBDA = 1.0
    THRESHOLD = 2.0
    LEXICON = {
        "cúi": (1, ["cuối", "cúi"]),
        "chúi": (1, ["chuối", "chúi"]),
        "cừi": (1, ["cười", "cừi"]),
        "muống": (10, ["muốn", "muống"]),
        "dui": (12, ["vui", "dui"]),
    }

    def score_segment(
        self,
        text: str,
        group_probabilities: dict[int, float],
        known_terms: set[str],
    ) -> list[PhoneticCandidateResult]:
        results: list[PhoneticCandidateResult] = []
        cursor = 0
        lowered_terms = {t.lower() for t in known_terms}
        for token in text.split():
            start = text.find(token, cursor)
            end = start + len(token)
            cursor = end
            clean = token.strip(".,!?;:\"'").lower()
            if clean in lowered_terms or clean not in self.LEXICON:
                continue
            group_id, candidates = self.LEXICON[clean]
            p = group_probabilities.get(group_id, 0.0)
            if p < 0.2:
                continue
            # Context LM log-prob delta mock (+3.0 favoring standard word)
            delta = 3.0 + self.LAMBDA * math.log(max(p, 1e-6))
            if p >= 0.6 and delta > self.THRESHOLD:
                results.append(
                    PhoneticCandidateResult(
                        char_start=start,
                        char_end=end,
                        original_word=token,
                        replacement_word=candidates[0],
                        candidates=candidates[:3],
                        phonetic_group_id=group_id,
                        delta_score=round(delta, 4),
                        status="changed",
                    )
                )
            elif 0.2 <= p < 0.6:
                results.append(
                    PhoneticCandidateResult(
                        char_start=start,
                        char_end=end,
                        original_word=token,
                        replacement_word="",
                        candidates=candidates[:3],
                        phonetic_group_id=group_id,
                        delta_score=round(delta, 4),
                        status="uncertain",
                    )
                )
        return results


class MockPostASRDetectorAdapter:
    """Deterministic D1-D5 detector adapter merging overlapping spans."""

    def detect_spans(
        self,
        text: str,
        nbest: list[str],
        meeting_terms: list[str],
        units: list[str],
    ) -> list[DetectedSpanResult]:
        raw_hits: list[DetectedSpanResult] = []
        lower_text = text.lower()
        for term in meeting_terms:
            idx = lower_text.find(term.lower())
            if idx != -1:
                raw_hits.append(
                    DetectedSpanResult(
                        char_start=idx,
                        char_end=idx + len(term),
                        span_types=["known_term"],
                        signals={"D1": term},
                        score=0.9,
                    )
                )
        for unit in units:
            idx = lower_text.find(unit.lower())
            if idx != -1:
                raw_hits.append(
                    DetectedSpanResult(
                        char_start=idx,
                        char_end=idx + len(unit),
                        span_types=["number"],
                        signals={"D5": unit},
                        score=0.95,
                    )
                )
        if len(nbest) > 1 and nbest[0] != nbest[1]:
            raw_hits.append(
                DetectedSpanResult(
                    char_start=0,
                    char_end=min(len(text), 12),
                    span_types=["uncertain"],
                    signals={"D3": True},
                    score=0.6,
                )
            )
        # Merge overlapping spans
        if not raw_hits:
            return []
        raw_hits.sort(key=lambda h: (h.char_start, h.char_end))
        merged: list[DetectedSpanResult] = [raw_hits[0]]
        for hit in raw_hits[1:]:
            prev = merged[-1]
            if hit.char_start <= prev.char_end:
                merged[-1] = DetectedSpanResult(
                    char_start=prev.char_start,
                    char_end=max(prev.char_end, hit.char_end),
                    span_types=sorted(set(prev.span_types + hit.span_types)),
                    signals={**prev.signals, **hit.signals},
                    score=max(prev.score, hit.score),
                )
            else:
                merged.append(hit)
        return merged


class MockLLMReviewAdapter:
    """Deterministic constrained LLM review adapter with test hooks."""

    GUESS_MAP = {
        "sắt đao": "shutdown",
        "tơn ơ rao": "turnaround",
        "kết ta lít": "catalyst",
    }

    def review_marked_spans(
        self,
        meeting_id: str,  # noqa: ARG002
        items: list[LLMReviewInput],
    ) -> list[LLMReviewDecision]:
        if getattr(settings, "HOPRO_MOCK_LLM_TIMEOUT", False):
            raise TimeoutError("Simulated LLM endpoint timeout")

        decisions: list[LLMReviewDecision] = []
        for item in items:
            lowered = item.original_word.strip().lower()
            if getattr(settings, "HOPRO_MOCK_LLM_HALLUCINATE", False):
                decisions.append(
                    LLMReviewDecision(
                        span_id=item.span_id,
                        action="select",
                        word="__NOT_IN_CANDIDATES__",
                        rationale="Simulated invalid candidate selection.",
                    )
                )
                continue

            if "tỷ" in lowered or "triệu" in lowered:
                decisions.append(
                    LLMReviewDecision(
                        span_id=item.span_id,
                        action="keep",
                        word=None,
                        rationale="Ambiguous numeric shorthand kept for speaker confirmation.",
                    )
                )
            elif item.candidates:
                decisions.append(
                    LLMReviewDecision(
                        span_id=item.span_id,
                        action="select",
                        word=item.candidates[0],
                        rationale="Candidate matches surrounding refinery context.",
                    )
                )
            elif lowered in self.GUESS_MAP:
                decisions.append(
                    LLMReviewDecision(
                        span_id=item.span_id,
                        action="guess",
                        word=self.GUESS_MAP[lowered],
                        rationale="Inferred technical term from context.",
                    )
                )
            else:
                decisions.append(
                    LLMReviewDecision(
                        span_id=item.span_id,
                        action="guess",
                        word=item.original_word,
                        rationale="Low-confidence guess flagged for Secretary review.",
                    )
                )
        return decisions


class LiveLLMReviewAdapter:
    """OpenAI-compatible constrained LLM reviewer for local Qwen3.5-4B."""

    def __init__(self, endpoint: str):
        self.endpoint = endpoint.rstrip("/")

    def review_marked_spans(
        self,
        meeting_id: str,
        items: list[LLMReviewInput],
    ) -> list[LLMReviewDecision]:
        payload = {
            "meeting_id": meeting_id,
            "items": [
                {
                    "span_id": it.span_id,
                    "original_word": it.original_word,
                    "candidates": it.candidates,
                    "context_text": it.context_text,
                    "meeting_terms": it.meeting_terms,
                }
                for it in items
            ],
        }
        resp = requests.post(
            f"{self.endpoint}/review-marked",
            json=payload,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        return [
            LLMReviewDecision(
                span_id=str(row["span_id"]),
                action=str(row["action"]),
                word=row.get("word"),
                rationale=str(row.get("rationale", "")),
            )
            for row in data.get("decisions", [])
        ]


class MockMinutesDraftAdapter:
    """Deterministic Vietnamese meeting minutes builder."""

    def draft_minutes(
        self,
        meeting_meta: dict,
        segments: list[dict],
        conclusions: list[dict],
    ) -> dict:
        transcript_excerpt = " ".join(
            seg.get("final_text", "") for seg in segments[:5]
        ).strip()
        summary_text = (
            f"Cuộc họp {meeting_meta.get('title', '')} đã thảo luận các nội dung trọng tâm. "
            + transcript_excerpt
        ).strip()
        return {
            "title": meeting_meta.get("title", ""),
            "date": meeting_meta.get("scheduled_at", ""),
            "mode": meeting_meta.get("mode", "in_room"),
            "chair": meeting_meta.get("chair_name", ""),
            "secretary": meeting_meta.get("secretary_name", ""),
            "participants": meeting_meta.get("participant_names", []),
            "summary": summary_text,
            "sections": [
                {
                    "heading": "Nội dung thảo luận",
                    "body": "\n".join(
                        f"- {seg.get('speaker_name', 'Thành viên')}: {seg.get('final_text', '')}"
                        for seg in segments
                    ),
                }
            ],
            "conclusions": conclusions,
        }


class LiveMinutesDraftAdapter:
    """HTTP adapter calling local Qwen3.5-4B minutes drafting endpoint."""

    def __init__(self, endpoint: str):
        self.endpoint = endpoint.rstrip("/")

    def draft_minutes(
        self,
        meeting_meta: dict,
        segments: list[dict],
        conclusions: list[dict],
    ) -> dict:
        resp = requests.post(
            f"{self.endpoint}/minutes-draft",
            json={
                "meeting_meta": meeting_meta,
                "segments": segments,
                "conclusions": conclusions,
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()


def _raise_unconfigured(service_name: str) -> None:
    """Fail closed when HOPRO_AI_MODE='live' lacks a configured adapter or endpoint."""
    raise HoproAPIException(
        code="AI_SERVICE_UNCONFIGURED",
        message=f"Live AI service '{service_name}' is not configured.",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        details={"service": service_name, "ai_mode": "live"},
    )


def get_enrollment_scorer() -> EnrollmentScorerAdapter:
    """Resolve active EnrollmentScorerAdapter from HOPRO_AI_MODE."""
    if get_ai_mode() == "live":
        endpoint = getattr(settings, "HOPRO_ENROLLMENT_ENDPOINT", None)
        if not endpoint:
            _raise_unconfigured("enrollment")
        return LiveEnrollmentScorer(endpoint)
    return MockEnrollmentScorer()


def get_llm_reviewer() -> LLMReviewAdapter:
    """Resolve active LLMReviewAdapter from HOPRO_AI_MODE."""
    if get_ai_mode() == "live":
        endpoint = getattr(settings, "HOPRO_LLM_ENDPOINT", None)
        if not endpoint:
            _raise_unconfigured("llm_reviewer")
        return LiveLLMReviewAdapter(endpoint)
    return MockLLMReviewAdapter()


def get_minutes_drafter() -> MinutesDraftAdapter:
    """Resolve active MinutesDraftAdapter from HOPRO_AI_MODE."""
    if get_ai_mode() == "live":
        endpoint = getattr(settings, "HOPRO_LLM_ENDPOINT", None)
        if not endpoint:
            _raise_unconfigured("minutes_drafter")
        return LiveMinutesDraftAdapter(endpoint)
    return MockMinutesDraftAdapter()


def get_asr_adapter() -> LiveASRAdapter:
    """Resolve active LiveASRAdapter."""
    if get_ai_mode() == "live":
        _raise_unconfigured("asr")
    return MockLiveASRAdapter()


def get_phonetic_scorer() -> PhoneticScorerAdapter:
    """Resolve active PhoneticScorerAdapter."""
    if get_ai_mode() == "live":
        _raise_unconfigured("phonetic_scorer")
    return MockPhoneticScorerAdapter()


def get_post_asr_detector() -> PostASRDetectorAdapter:
    """Resolve active PostASRDetectorAdapter."""
    if get_ai_mode() == "live":
        _raise_unconfigured("post_asr_detector")
    return MockPostASRDetectorAdapter()
