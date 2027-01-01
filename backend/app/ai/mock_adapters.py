"""Deterministic mock AI adapters for `HOPRO_AI_MODE=mock` and tests."""

import asyncio
import hashlib
import io
import math
import struct
import wave
from collections.abc import AsyncIterator
from typing import Any

from app.ai.protocols import (
    AskAIChunk,
    AskAICitation,
    ASRSegmentResult,
    DetectedSpanResult,
    EnrollmentScoreResult,
    GroupObservation,
    LLMReviewDecision,
    LLMReviewInput,
    PhoneticCandidateResult,
)


def compute_audio_rms_db(audio_bytes: bytes) -> float:
    """Compute RMS level in dBFS from WAV PCM or raw byte buffer."""
    if not audio_bytes:
        return -96.0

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

    if len(audio_bytes) >= 2 and not any(audio_bytes):
        return -96.0

    centered = [(b - 128) / 128.0 for b in audio_bytes[:4096]]
    mean_sq = sum(val * val for val in centered) / max(1, len(centered))
    rms = math.sqrt(mean_sq)
    return -96.0 if rms <= 1e-5 else 20.0 * math.log10(rms)


def format_ms_timestamp(ms: int) -> str:
    """Format milliseconds into `[MM:SS]` string."""
    total_sec = max(0, int(ms) // 1000)
    minutes, seconds = divmod(total_sec, 60)
    return f"[{minutes:02d}:{seconds:02d}]"


class MockEnrollmentScorer:
    """Deterministic enrollment scorer supporting Round 1 -> Round 2 adaptive enrollment."""

    MIN_RMS_DB = -45.0

    async def score_sentence(
        self,
        sentence_id: int,
        targets: list[dict[str, Any]],
        audio_bytes: bytes,
        mime_type: str = "audio/wav",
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

    async def transcribe_chunk(
        self,
        audio_pcm: bytes,
        speaker_id: str,
        hotwords: list[str],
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

    async def score_segment(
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

    async def detect_spans(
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
    """Deterministic constrained LLM review adapter."""

    GUESS_MAP = {
        "sắt đao": "shutdown",
        "tơn ơ rao": "turnaround",
        "kết ta lít": "catalyst",
    }

    async def review_marked_spans(
        self,
        meeting_id: str,
        items: list[LLMReviewInput],
    ) -> list[LLMReviewDecision]:
        decisions: list[LLMReviewDecision] = []
        for item in items:
            lowered = item.original_word.strip().lower()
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


class MockMinutesDraftAdapter:
    """Deterministic Vietnamese meeting minutes builder with TL;DR, decisions & action items."""

    async def draft_minutes(
        self,
        meeting_meta: dict[str, Any],
        segments: list[dict[str, Any]],
        conclusions: list[dict[str, Any]],
    ) -> dict[str, Any]:
        transcript_excerpt = " ".join(
            seg.get("final_text", "") for seg in segments[:5]
        ).strip()
        summary_text = (
            f"Cuộc họp {meeting_meta.get('title', '')} đã thảo luận các nội dung trọng tâm. "
            + transcript_excerpt
        ).strip()
        tldr_points = [
            f"Cuộc họp '{meeting_meta.get('title', '')}' có "
            f"{len(meeting_meta.get('participant_names', []))} thành viên tham dự.",
            f"Ghi nhận {len(segments)} đoạn phát biểu và {len(conclusions)} kết luận chính thức.",
        ]
        if transcript_excerpt:
            tldr_points.append(transcript_excerpt[:240])

        action_items = [
            {
                "id": c.get("id"),
                "content": c.get("content", ""),
                "assignee_name": c.get("assignee_name"),
                "due_date": c.get("due_date"),
                "source_segment_ids": c.get("source_segment_ids", []),
            }
            for c in conclusions
        ]
        return {
            "title": meeting_meta.get("title", ""),
            "date": meeting_meta.get("scheduled_at", ""),
            "mode": meeting_meta.get("mode", "in_room"),
            "chair": meeting_meta.get("chair_name", ""),
            "secretary": meeting_meta.get("secretary_name", ""),
            "participants": meeting_meta.get("participant_names", []),
            "tldr": tldr_points,
            "key_decisions": [c.get("content", "") for c in conclusions],
            "action_items": action_items,
            "summary": summary_text,
            "sections": [
                {
                    "heading": "Nội dung thảo luận",
                    "body": "\n".join(
                        f"- {format_ms_timestamp(seg.get('start_ms', 0))} "
                        f"{seg.get('speaker_name', 'Thành viên')}: {seg.get('final_text', '')}"
                        for seg in segments
                    ),
                }
            ],
            "conclusions": conclusions,
        }


class MockAskAIAdapter:
    """Deterministic grounded streaming Q&A adapter with `[MM:SS]` timestamp citations."""

    async def stream_answer(
        self,
        *,
        meeting_title: str,
        question: str,
        segments: list[dict[str, Any]],
        conclusions: list[dict[str, Any]],
    ) -> AsyncIterator[AskAIChunk]:
        keywords = {
            tok.strip(".,?!:;").lower()
            for tok in question.split()
            if len(tok.strip(".,?!:;")) >= 3
        }
        scored: list[tuple[int, dict[str, Any]]] = []
        for seg in segments:
            text = str(seg.get("final_text") or "")
            lower = text.lower()
            overlap = sum(1 for kw in keywords if kw in lower)
            scored.append((overlap, seg))
        scored.sort(key=lambda item: item[0], reverse=True)
        top_segs = [s for _, s in scored[:3]]

        citations = [
            AskAICitation(
                segment_id=str(seg["id"]),
                timestamp=format_ms_timestamp(int(seg.get("start_ms", 0))),
                start_ms=int(seg.get("start_ms", 0)),
                speaker_name=str(seg.get("speaker_name") or "Thành viên"),
                excerpt=str(seg.get("final_text") or "")[:160],
            )
            for seg in top_segs
        ]

        if not segments:
            answer = (
                f"Cuộc họp '{meeting_title}' hiện chưa có đoạn transcript nào để trả lời "
                f"câu hỏi: \"{question}\"."
            )
        else:
            lines = [f"Dựa trên nội dung cuộc họp '{meeting_title}':"]
            for cit in citations:
                lines.append(f"- {cit.timestamp} **{cit.speaker_name}**: {cit.excerpt}")
            if conclusions:
                lines.append("Kết luận liên quan:")
                for conc in conclusions[:3]:
                    lines.append(f"- {conc.get('content', '')}")
            answer = "\n".join(lines)

        words = answer.split(" ")
        chunk_size = 6
        for idx in range(0, len(words), chunk_size):
            piece = " ".join(words[idx : idx + chunk_size])
            if idx + chunk_size < len(words):
                piece += " "
            yield AskAIChunk(
                delta=piece,
                citations=citations if idx == 0 else [],
            )
            await asyncio.sleep(0)
