"""Tests for OpenAPI schema generation, routes, and common envelopes."""

from fastapi.testclient import TestClient

from app.schemas.common import ErrorEnvelope, PaginatedResponse


def test_openapi_schema_and_docs_available(client: TestClient) -> None:
    resp = client.get("/api/v1.0/openapi.json")
    assert resp.status_code == 200
    schema = resp.json()
    paths = schema["paths"]

    expected_paths = {
        "/healthz",
        "/readyz",
        "/api/v1.0/config/",
        "/api/v1.0/authenticate/",
        "/api/v1.0/callback/",
        "/api/v1.0/logout/",
        "/api/v1.0/users/me/",
        "/api/v1.0/users/",
        "/api/v1.0/users/{user_id}/",
        "/api/v1.0/users/exchange-access-token/",
        "/api/v1.0/rooms/",
        "/api/v1.0/rooms/{room_ref}/",
        "/api/v1.0/rooms/{room_ref}/join/",
        "/api/v1.0/rooms/webhooks-livekit/",
        "/api/v1.0/recordings/",
        "/api/v1.0/recordings/media-auth/",
        "/api/v1.0/files",
        "/api/v1.0/files/",
        "/api/v1.0/files/media-auth/",
        "/api/v1.0/diagnostics/connection/",
    }
    for path in expected_paths:
        assert path in paths, f"Missing expected OpenAPI path: {path}"


def test_paginated_and_error_envelopes() -> None:
    page = PaginatedResponse[str](count=1, next=None, previous=None, results=["a"])
    assert page.model_dump() == {
        "count": 1,
        "next": None,
        "previous": None,
        "results": ["a"],
    }

    err = ErrorEnvelope(error={"code": "FORBIDDEN", "message": "Denied", "details": {}})
    assert err.model_dump() == {
        "error": {"code": "FORBIDDEN", "message": "Denied", "details": {}}
    }
