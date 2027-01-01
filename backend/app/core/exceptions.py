"""Unified HopRo error envelope and FastAPI exception handlers."""

from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class HoproErrorDetail(BaseModel):
    """Structured error payload inside HopRo's canonical error envelope."""

    code: str
    message: str
    details: dict[str, Any] | list[Any] = Field(default_factory=dict)


class HoproErrorEnvelope(BaseModel):
    """Canonical error response envelope `{error: {code, message, details}}`."""

    error: HoproErrorDetail


class HoproAPIException(Exception):
    """Typed application exception rendering the canonical HopRo error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | list[Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details if details is not None else {}
        self.headers = headers
        super().__init__(message)


def hopro_error_response(
    code: str,
    message: str,
    status_code: int = status.HTTP_400_BAD_REQUEST,
    details: dict[str, Any] | list[Any] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build a JSONResponse matching `{error: {code, message, details}}`."""
    payload = HoproErrorEnvelope(
        error=HoproErrorDetail(
            code=code,
            message=message,
            details=details if details is not None else {},
        )
    )
    return JSONResponse(
        content=payload.model_dump(),
        status_code=status_code,
        headers=headers,
    )


def _status_to_code(status_code: int) -> str:
    """Map standard HTTP status codes to canonical error codes."""
    mapping = {
        status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
        status.HTTP_401_UNAUTHORIZED: "UNAUTHENTICATED",
        status.HTTP_403_FORBIDDEN: "FORBIDDEN",
        status.HTTP_404_NOT_FOUND: "NOT_FOUND",
        status.HTTP_409_CONFLICT: "CONFLICT",
        status.HTTP_422_UNPROCESSABLE_ENTITY: "VALIDATION_ERROR",
        status.HTTP_429_TOO_MANY_REQUESTS: "RATE_LIMITED",
    }
    return mapping.get(status_code, "ERROR")


def register_exception_handlers(app: FastAPI) -> None:
    """Register unified HopRo exception handlers on a FastAPI instance."""

    @app.exception_handler(HoproAPIException)
    async def _handle_hopro_api_exception(
        _request: Request, exc: HoproAPIException
    ) -> JSONResponse:
        return hopro_error_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
            headers=exc.headers,
        )

    @app.exception_handler(HTTPException)
    async def _handle_http_exception(
        _request: Request, exc: HTTPException
    ) -> JSONResponse:
        if isinstance(exc.detail, dict) and "code" in exc.detail:
            code = str(exc.detail["code"])
            message = str(exc.detail.get("message", "Request failed."))
            details = exc.detail.get("details", {})
        else:
            code = _status_to_code(exc.status_code)
            message = str(exc.detail) if exc.detail else "Request failed."
            details = {}

        return hopro_error_response(
            code=code,
            message=message,
            status_code=exc.status_code,
            details=details,
            headers=dict(exc.headers) if exc.headers else None,
        )

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return hopro_error_response(
            code="VALIDATION_ERROR",
            message="Invalid request payload.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details={"errors": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected_exception(
        _request: Request, _exc: Exception
    ) -> JSONResponse:
        return hopro_error_response(
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal error occurred.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details={},
        )
