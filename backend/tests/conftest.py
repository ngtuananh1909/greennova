"""Pytest configuration and shared fixtures for GreenNova backend tests."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Provide isolated test settings without external DB/Redis requirements."""
    return Settings(
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        REDIS_URL="redis://localhost:6379/15",
        SECRET_KEY="test-secret-key-at-least-32-bytes-long-for-jwt",
        LIVEKIT_API_KEY="testkey",
        LIVEKIT_API_SECRET="testsecret",
        LIVEKIT_API_URL="ws://localhost:7880",
        OIDC_ENABLED=False,
        HOPRO_AI_MODE="mock",
        HOPRO_INTERNAL_API_TOKEN="internal-secret-token",
    )


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    """Return FastAPI TestClient overriding settings dependency."""
    app = create_app(test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    return TestClient(app)
