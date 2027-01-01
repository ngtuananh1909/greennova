"""Tests for application configuration, healthz, core config, OIDC flag, and diagnostics."""

from fastapi.testclient import TestClient

from app.core.config import Settings


def test_settings_normalizes_postgres_url() -> None:
    cfg = Settings(DATABASE_URL="postgres://user:pass@db:5432/meet")
    assert cfg.DATABASE_URL == "postgresql+psycopg://user:pass@db:5432/meet"

    cfg2 = Settings(DATABASE_URL="postgresql://user:pass@db:5432/meet")
    assert cfg2.DATABASE_URL == "postgresql+psycopg://user:pass@db:5432/meet"


def test_healthz(client: TestClient) -> None:
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_frontend_config_endpoint(client: TestClient) -> None:
    resp = client.get("/api/v1.0/config/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["LANGUAGE_CODE"] == "en-us"
    assert data["is_silent_login_enabled"] is False
    assert "recording" in data
    assert "background_image" in data
    assert "livekit" in data
    assert data["diagnostics"]["connection_test_enabled"] is True


def test_oidc_authenticate_returns_404_when_disabled(client: TestClient) -> None:
    resp = client.get("/api/v1.0/authenticate/", follow_redirects=False)
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "OIDC_DISABLED"


def test_diagnostics_connection_returns_livekit_token(client: TestClient) -> None:
    resp = client.post("/api/v1.0/diagnostics/connection/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["livekit"]["url"] == "ws://localhost:7880"
    assert data["livekit"]["room"].startswith("connection-test-")
    assert isinstance(data["livekit"]["token"], str)
    assert len(data["livekit"]["token"]) > 20
