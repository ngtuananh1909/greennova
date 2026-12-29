"""Standardized HopRo API error envelope and exception handling."""

from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_default_exception_handler


class HoproAPIException(APIException):
    """Typed HopRo API exception rendering the canonical error envelope."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict | list | None = None,
    ):
        self.error_code = code
        self.error_message = message
        self.status_code = status_code
        self.error_details = details if details is not None else {}
        super().__init__(detail=message, code=code)


def hopro_error_response(
    code: str,
    message: str,
    status_code: int = status.HTTP_400_BAD_REQUEST,
    details: dict | list | None = None,
) -> Response:
    """Build a JSON response matching HopRo's canonical error schema."""
    return Response(
        {
            "error": {
                "code": code,
                "message": message,
                "details": details if details is not None else {},
            }
        },
        status=status_code,
    )


def hopro_exception_handler(exc, context):
    """Convert HopRo and DRF exceptions into the canonical error envelope."""
    if isinstance(exc, HoproAPIException):
        return hopro_error_response(
            code=exc.error_code,
            message=exc.error_message,
            status_code=exc.status_code,
            details=exc.error_details,
        )

    response = drf_default_exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        code = "UNAUTHENTICATED"
        message = str(exc.detail)
        details = {}
    elif isinstance(exc, PermissionDenied):
        code = getattr(exc, "error_code", None) or "FORBIDDEN"
        message = str(exc.detail)
        details = {}
    elif isinstance(exc, NotFound):
        code = "NOT_FOUND"
        message = str(exc.detail)
        details = {}
    elif isinstance(exc, ValidationError):
        code = "VALIDATION_ERROR"
        message = "Invalid request payload."
        details = response.data if isinstance(response.data, dict) else {"errors": response.data}
    else:
        code = getattr(exc, "default_code", "ERROR").upper()
        message = str(getattr(exc, "detail", "Request failed."))
        details = response.data if isinstance(response.data, dict) else {}

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }
    return response


class HoproViewMixin:
    """Mixin ensuring DRF views emit HopRo's canonical error envelope."""

    def get_exception_handler(self):
        return hopro_exception_handler
