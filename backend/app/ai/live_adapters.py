"""Live AI adapters (vLLM / Qwen3.5-4B OpenAI-compatible & ASR/enrollment HTTP) + factory."""

import json
from collections.abc import AsyncIterator
from typing import Any, Literal

from fastapi import status
from pydantic import BaseModel, Field, ValidationError

from app.ai.client import (
    build_async_openai_client,
    get_asr_circuit_breaker,
    get_http_client,
    get_llm_circuit_breaker,
    retry_async,
)
from app.ai.mock_adapters import (
    MockAskAIAdapter,
    MockEnrollmentScorer,
    MockLiveASRAdapter,
    MockLLMReviewAdapter,
    MockMinutesDraftAdapter,
    MockPhoneticScorerAdapter,
    MockPostASRDetectorAdapter,
    format_ms_timestamp,
)
from app.ai.protocols import (
    AskAIAdapter,
    AskAIChunk,
    AskAICitation,
    ASRSegmentResult,
    EnrollmentScorerAdapter,
    EnrollmentScoreResult,
    GroupObservation,
    LiveASRAdapter,
    LLMReviewAdapter,
    LLMReviewDecision,
    LLMReviewInput,
    MinutesDraftAdapter,
    PhoneticScorerAdapter,
    PostASRDetectorAdapter,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import HoproAPIException


def get_ai_mode(settings: Settings | None = None) -> str:
    """Return active AI mode ('mock' or 'live')."""
    cfg = settings or get_settings()
    return str(cfg.HOPRO_AI_MODE).strip().lower() or "mock"


class _LLMDecisionItem(BaseModel):
    span_id: str
    action: Literal["select", "keep", "guess"]
    word: str | None = None
    rationale: str = ""


class _LLMDecisionBatch(BaseModel):
    decisions: list[_LLMDecisionItem] = Field(default_factory=list)


class LiveEnrollmentScorer:
    """Async HTTP adapter calling the live forced-alignment / enrollment service."""

    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint.rstrip("/")

    async def score_sentence(
        self,
        sentence_id: int,
        targets: list[dict[str, Any]],
        audio_bytes: bytes,
        mime_type: str = "audio/wav",
    ) -> EnrollmentScoreResult:
        client = get_http_client()
        breaker = get_asr_circuit_breaker()

        async def _call() -> EnrollmentScoreResult:
            resp = await client.post(
                f"{self.endpoint}/score-enrollment",
                files={"audio": ("enrollment.wav", audio_bytes, mime_type)},
                data={"sentence_id": str(sentence_id), "targets": json.dumps(targets)},
                timeout=15.0,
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

        return await breaker.execute(lambda: retry_async(_call, attempts=2))


class LiveASRHttpAdapter:
    """Async HTTP adapter calling live HopRo ASR endpoint."""

    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint.rstrip("/")

    async def transcribe_chunk(
        self,
        audio_pcm: bytes,
        speaker_id: str,
        hotwords: list[str],
    ) -> ASRSegmentResult:
        client = get_http_client()
        breaker = get_asr_circuit_breaker()

        async def _call() -> ASRSegmentResult:
            resp = await client.post(
                f"{self.endpoint}/transcribe-chunk",
                files={"audio": ("chunk.pcm", audio_pcm, "application/octet-stream")},
                data={"speaker_id": speaker_id, "hotwords": json.dumps(hotwords)},
                timeout=20.0,
            )
            resp.raise_for_status()
            data = resp.json()
            return ASRSegmentResult(
                raw_text=str(data.get("raw_text", "")),
                nbest=list(data.get("nbest") or [])[:8],
                snr_db=float(data.get("snr_db", 20.0)),
                start_ms=int(data.get("start_ms", 0)),
                end_ms=int(data.get("end_ms", 0)),
                asr_error=bool(data.get("asr_error", False)),
            )

        return await breaker.execute(lambda: retry_async(_call, attempts=2))


class ConstrainedLLMReviewAdapter:
    """OpenAI-compatible constrained LLM reviewer with Pydantic v2 schema enforcement."""

    def __init__(self, endpoint: str, model: str = "Qwen/Qwen3.5-4B") -> None:
        self.endpoint = endpoint.rstrip("/")
        self.model = model

    async def review_marked_spans(
        self,
        meeting_id: str,
        items: list[LLMReviewInput],
    ) -> list[LLMReviewDecision]:
        if not items:
            return []
        client = build_async_openai_client(self.endpoint, timeout_seconds=25.0)
        breaker = get_llm_circuit_breaker()
        user_payload = {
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

        async def _call() -> list[LLMReviewDecision]:
            resp = await client.chat.completions.create(
                model=self.model,
                temperature=0.0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a constrained Vietnamese meeting transcript reviewer. "
                            "Return strict JSON "
                            "`{decisions: [{span_id, action, word, rationale}]}` where action "
                            "is `select` (word MUST be in candidates), `keep`, or `guess`."
                        ),
                    },
                    {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
                ],
            )
            raw_content = resp.choices[0].message.content or "{}"
            try:
                parsed = _LLMDecisionBatch.model_validate_json(raw_content)
            except ValidationError as exc:
                raise ValueError(f"LLM output failed Pydantic schema validation: {exc}") from exc

            return [
                LLMReviewDecision(
                    span_id=d.span_id,
                    action=d.action,
                    word=d.word,
                    rationale=d.rationale,
                )
                for d in parsed.decisions
            ]

        return await breaker.execute(_call)


class LiveMinutesDraftAdapter:
    """OpenAI-compatible Vietnamese minutes drafter."""

    def __init__(self, endpoint: str, model: str = "Qwen/Qwen3.5-4B") -> None:
        self.endpoint = endpoint.rstrip("/")
        self.model = model

    async def draft_minutes(
        self,
        meeting_meta: dict[str, Any],
        segments: list[dict[str, Any]],
        conclusions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        client = build_async_openai_client(self.endpoint, timeout_seconds=45.0)
        breaker = get_llm_circuit_breaker()

        async def _call() -> dict[str, Any]:
            resp = await client.chat.completions.create(
                model=self.model,
                temperature=0.1,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Draft concise, factual Vietnamese meeting minutes JSON with keys: "
                            "tldr (list[str]), key_decisions (list[str]), action_items (list), "
                            "summary (str), sections (list[{heading, body}]), conclusions (list). "
                            "Never alter numeric values or invent facts outside the transcript."
                        ),
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "meeting_meta": meeting_meta,
                                "segments": segments,
                                "conclusions": conclusions,
                            },
                            ensure_ascii=False,
                        ),
                    },
                ],
            )
            data = json.loads(resp.choices[0].message.content or "{}")
            data.setdefault("title", meeting_meta.get("title", ""))
            data.setdefault("date", meeting_meta.get("scheduled_at", ""))
            data.setdefault("chair", meeting_meta.get("chair_name", ""))
            data.setdefault("secretary", meeting_meta.get("secretary_name", ""))
            data.setdefault("participants", meeting_meta.get("participant_names", []))
            data.setdefault("conclusions", conclusions)
            return data

        return await breaker.execute(_call)


class LiveAskAIAdapter:
    """Streaming grounded Q&A adapter over OpenAI-compatible vLLM endpoint."""

    def __init__(self, endpoint: str, model: str = "Qwen/Qwen3.5-4B") -> None:
        self.endpoint = endpoint.rstrip("/")
        self.model = model

    async def stream_answer(
        self,
        *,
        meeting_title: str,
        question: str,
        segments: list[dict[str, Any]],
        conclusions: list[dict[str, Any]],
    ) -> AsyncIterator[AskAIChunk]:
        client = build_async_openai_client(self.endpoint, timeout_seconds=45.0)
        breaker = get_llm_circuit_breaker()
        if not breaker.allow_request():
            raise HoproAPIException(
                code="AI_CIRCUIT_OPEN",
                message="Dịch vụ AI tạm thời quá tải, vui lòng thử lại sau.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        citations = [
            AskAICitation(
                segment_id=str(seg["id"]),
                timestamp=format_ms_timestamp(int(seg.get("start_ms", 0))),
                start_ms=int(seg.get("start_ms", 0)),
                speaker_name=str(seg.get("speaker_name") or "Thành viên"),
                excerpt=str(seg.get("final_text") or "")[:160],
            )
            for seg in segments[:5]
        ]

        context_lines = [
            f"{format_ms_timestamp(int(seg.get('start_ms', 0)))} "
            f"{seg.get('speaker_name', 'Thành viên')}: {seg.get('final_text', '')}"
            for seg in segments[:80]
        ]
        if conclusions:
            context_lines.append("\nKết luận:")
            context_lines.extend(f"- {c.get('content', '')}" for c in conclusions)

        try:
            stream = await client.chat.completions.create(
                model=self.model,
                temperature=0.2,
                stream=True,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Trả lời câu hỏi bằng tiếng Việt dựa trên nội dung cuộc họp dưới đây. "
                            "Luôn trích dẫn mốc thời gian dạng [MM:SS] khi nhắc đến phát biểu."
                        ),
                    },
                    {
                        "role": "user",
                        "content": (
                            f"Cuộc họp: {meeting_title}\n\nTranscript:\n"
                            + "\n".join(context_lines)
                            + f"\n\nCâu hỏi: {question}"
                        ),
                    },
                ],
            )
            first = True
            async for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yield AskAIChunk(delta=delta, citations=citations if first else [])
                    first = False
            breaker.record_success()
        except Exception:
            breaker.record_failure()
            raise


def _raise_unconfigured(service_name: str) -> Any:
    raise HoproAPIException(
        code="AI_SERVICE_UNCONFIGURED",
        message=f"Live AI service '{service_name}' is not configured.",
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        details={"service": service_name, "ai_mode": "live"},
    )


def get_enrollment_scorer(settings: Settings | None = None) -> EnrollmentScorerAdapter:
    cfg = settings or get_settings()
    if get_ai_mode(cfg) == "live":
        if not cfg.HOPRO_ENROLLMENT_ENDPOINT:
            _raise_unconfigured("enrollment")
        return LiveEnrollmentScorer(cfg.HOPRO_ENROLLMENT_ENDPOINT)
    return MockEnrollmentScorer()


def get_llm_reviewer(settings: Settings | None = None) -> LLMReviewAdapter:
    cfg = settings or get_settings()
    if get_ai_mode(cfg) == "live":
        if not cfg.HOPRO_LLM_ENDPOINT:
            _raise_unconfigured("llm_reviewer")
        return ConstrainedLLMReviewAdapter(cfg.HOPRO_LLM_ENDPOINT)
    return MockLLMReviewAdapter()


def get_minutes_drafter(settings: Settings | None = None) -> MinutesDraftAdapter:
    cfg = settings or get_settings()
    if get_ai_mode(cfg) == "live":
        if not cfg.HOPRO_LLM_ENDPOINT:
            _raise_unconfigured("minutes_drafter")
        return LiveMinutesDraftAdapter(cfg.HOPRO_LLM_ENDPOINT)
    return MockMinutesDraftAdapter()


def get_asr_adapter(settings: Settings | None = None) -> LiveASRAdapter:
    cfg = settings or get_settings()
    if get_ai_mode(cfg) == "live":
        if not cfg.HOPRO_ASR_ENDPOINT:
            _raise_unconfigured("asr")
        return LiveASRHttpAdapter(cfg.HOPRO_ASR_ENDPOINT)
    return MockLiveASRAdapter()


def get_phonetic_scorer(settings: Settings | None = None) -> PhoneticScorerAdapter:
    cfg = settings or get_settings()
    if get_ai_mode(cfg) == "live":
        _raise_unconfigured("phonetic_scorer")
    return MockPhoneticScorerAdapter()


def get_post_asr_detector(settings: Settings | None = None) -> PostASRDetectorAdapter:
    cfg = settings or get_settings()
    if get_ai_mode(cfg) == "live":
        _raise_unconfigured("post_asr_detector")
    return MockPostASRDetectorAdapter()


def get_ask_ai_adapter(settings: Settings | None = None) -> AskAIAdapter:
    cfg = settings or get_settings()
    if get_ai_mode(cfg) == "live":
        if not cfg.HOPRO_LLM_ENDPOINT:
            _raise_unconfigured("ask_ai")
        return LiveAskAIAdapter(cfg.HOPRO_LLM_ENDPOINT)
    return MockAskAIAdapter()
