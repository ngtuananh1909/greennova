"""Common API envelopes matching DRF pagination and HopRo error contract."""

from pydantic import BaseModel

from app.core.exceptions import HoproErrorDetail, HoproErrorEnvelope

ErrorDetail = HoproErrorDetail
ErrorEnvelope = HoproErrorEnvelope


class PaginatedResponse[T](BaseModel):
    """DRF-compatible paginated response `{count, next, previous, results}`."""

    count: int
    next: str | None = None
    previous: str | None = None
    results: list[T]
