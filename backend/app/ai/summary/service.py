"""Async summary service folded from `src/summary/summary/core/llm_service.py`."""

from typing import Any

from app.ai.client import build_async_openai_client, get_llm_circuit_breaker
from app.ai.summary.prompts import PROMPT_SYSTEM_NEXT_STEP, PROMPT_SYSTEM_TLDR
from app.core.config import Settings, get_settings


class AsyncSummaryService:
    """Async OpenAI-compatible summarization service respecting `HOPRO_AI_MODE`."""

    def __init__(
        self,
        settings: Settings | None = None,
        model: str = "Qwen/Qwen3.5-4B",
    ) -> None:
        self._settings = settings or get_settings()
        self._model = model

    async def summarize_transcript(self, content: str) -> dict[str, Any]:
        """Generate a TL;DR and next-steps summary in mock or live mode."""
        if (
            str(self._settings.HOPRO_AI_MODE).lower() != "live"
            or not self._settings.HOPRO_LLM_ENDPOINT
        ):
            excerpt = content.strip().splitlines()[0][:240] if content.strip() else ""
            return {
                "tldr": f"Tóm tắt nội dung chính: {excerpt}" if excerpt else "",
                "next_steps": [],
                "mode": "mock",
            }

        client = build_async_openai_client(self._settings.HOPRO_LLM_ENDPOINT, timeout_seconds=45.0)
        breaker = get_llm_circuit_breaker()

        async def _call() -> dict[str, Any]:
            tldr_resp = await client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": PROMPT_SYSTEM_TLDR},
                    {"role": "user", "content": content},
                ],
            )
            next_resp = await client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": PROMPT_SYSTEM_NEXT_STEP},
                    {"role": "user", "content": content},
                ],
            )
            return {
                "tldr": tldr_resp.choices[0].message.content or "",
                "next_steps_raw": next_resp.choices[0].message.content or "",
                "mode": "live",
            }

        return await breaker.execute(_call)
