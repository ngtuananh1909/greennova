"""Transcript formatting folded from `src/summary/summary/core/transcript_formatter.py`."""

from typing import Any


class TranscriptFormatter:
    """Formats diarized segments into readable conversation text."""

    def __init__(self, hallucination_patterns: list[str] | None = None) -> None:
        self.hallucination_patterns = hallucination_patterns or ["Vap'n'Roll Thierry"]

    def format(self, transcription: dict[str, Any] | list[dict[str, Any]]) -> str:
        """Format speaker-labeled segments into clean Markdown text."""
        segments = (
            transcription.get("segments", [])
            if isinstance(transcription, dict)
            else transcription
        )
        if not segments:
            return ""

        lines: list[str] = []
        previous_speaker: str | None = None
        for seg in segments:
            speaker = str(seg.get("speaker") or "UNKNOWN_SPEAKER")
            text = str(seg.get("text") or "").strip()
            if not text:
                continue
            if speaker != previous_speaker:
                lines.append(f"\n\n**{speaker}**: {text}")
            else:
                lines.append(f" {text}")
            previous_speaker = speaker

        content = "".join(lines).strip()
        for pattern in self.hallucination_patterns:
            content = content.replace(pattern, "")
        return content
