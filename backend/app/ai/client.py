"""Shared async HTTP/OpenAI client helpers with timeouts, retries, and circuit breaker."""

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TypeVar

import httpx
from openai import AsyncOpenAI

T = TypeVar("T")


class CircuitBreakerOpenError(RuntimeError):
    """Raised when an AI upstream circuit breaker is open."""


@dataclass
class CircuitBreaker:
    """Lightweight sliding-window failure circuit breaker for upstream AI calls."""

    failure_threshold: int = 5
    recovery_timeout_seconds: float = 30.0
    _failure_count: int = 0
    _opened_at: float | None = None

    def allow_request(self) -> bool:
        """Check whether upstream call is permitted in current state."""
        if self._opened_at is None:
            return True
        if (time.monotonic() - self._opened_at) >= self.recovery_timeout_seconds:
            return True
        return False

    def record_success(self) -> None:
        self._failure_count = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self.failure_threshold:
            self._opened_at = time.monotonic()

    async def execute(self, fn: Callable[[], Awaitable[T]]) -> T:
        """Execute an async callable guarded by the circuit breaker."""
        if not self.allow_request():
            raise CircuitBreakerOpenError("AI upstream circuit breaker is open.")
        try:
            result = await fn()
        except Exception:
            self.record_failure()
            raise
        self.record_success()
        return result


_SHARED_HTTP_CLIENT: httpx.AsyncClient | None = None
_LLM_BREAKER = CircuitBreaker()
_ASR_BREAKER = CircuitBreaker()


def get_http_client() -> httpx.AsyncClient:
    """Return shared async HTTPX client with sensible connection pooling and timeouts."""
    global _SHARED_HTTP_CLIENT  # noqa: PLW0603
    if _SHARED_HTTP_CLIENT is None or _SHARED_HTTP_CLIENT.is_closed:
        _SHARED_HTTP_CLIENT = httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=30.0, write=15.0, pool=5.0),
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )
    return _SHARED_HTTP_CLIENT


async def close_http_client() -> None:
    """Close shared async HTTPX client cleanly on app shutdown."""
    global _SHARED_HTTP_CLIENT  # noqa: PLW0603
    if _SHARED_HTTP_CLIENT is not None and not _SHARED_HTTP_CLIENT.is_closed:
        await _SHARED_HTTP_CLIENT.aclose()
        _SHARED_HTTP_CLIENT = None


def build_async_openai_client(
    endpoint: str,
    api_key: str = "EMPTY",
    timeout_seconds: float = 30.0,
) -> AsyncOpenAI:
    """Create an AsyncOpenAI client pointing at local vLLM / OpenAI-compatible server."""
    base = endpoint.rstrip("/")
    if not base.endswith("/v1"):
        base = f"{base}/v1"
    return AsyncOpenAI(
        base_url=base,
        api_key=api_key or "EMPTY",
        timeout=timeout_seconds,
        max_retries=2,
        http_client=get_http_client(),
    )


async def retry_async[R](
    fn: Callable[[], Awaitable[R]],
    *,
    attempts: int = 3,
    base_delay_seconds: float = 0.25,
) -> R:
    """Retry transient async calls with exponential backoff."""
    last_exc: Exception | None = None
    for idx in range(max(1, attempts)):
        try:
            return await fn()
        except (httpx.TransportError, httpx.TimeoutException, TimeoutError) as exc:
            last_exc = exc
            if idx + 1 >= attempts:
                raise
            await asyncio.sleep(base_delay_seconds * (2**idx))
    assert last_exc is not None  # noqa: S101
    raise last_exc


def get_llm_circuit_breaker() -> CircuitBreaker:
    return _LLM_BREAKER


def get_asr_circuit_breaker() -> CircuitBreaker:
    return _ASR_BREAKER
