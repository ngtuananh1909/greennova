"""Shared pytest fixtures for HopRo E01-E08 tests."""

import io
import math
import struct
import wave
import zipfile

import pytest
from rest_framework.test import APIClient

from core import factories

from hopro.models import AuthSource, HoproRole, HoproUserProfile


def make_wav_bytes(amplitude: int = 8000, frames: int = 1600, marker: bytes = b"") -> bytes:
    """Create a valid 16-bit mono WAV audio buffer for enrollment tests."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        samples = [int(amplitude * math.sin(2 * math.pi * 440 * i / 16000)) for i in range(frames)]
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return buf.getvalue() + marker


def make_docx_bytes(body_text: str) -> bytes:
    """Build a minimal valid OOXML .docx archive containing body_text."""
    xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{body_text}</w:t></w:r></w:p></w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", xml)
    return buf.getvalue()


def create_hopro_user(employee_id: str, role: str, password: str = "Password123"):
    """Create a core.User + HoproUserProfile with the requested role."""
    user = factories.UserFactory(full_name=f"BSR {employee_id}")
    user.set_password(password)
    user.save(update_fields=["password"])
    HoproUserProfile.objects.create(
        user=user,
        employee_id=employee_id,
        department="Phân xưởng RFCC",
        role=role,
        auth_source=AuthSource.EMPLOYEE_ID,
    )
    return user


@pytest.fixture
def api_client():
    """Return an unauthenticated DRF APIClient."""
    return APIClient()


@pytest.fixture
def admin_user(db):  # noqa: ARG001
    """Return a HopRo Admin user."""
    return create_hopro_user("BSR-ADMIN-01", HoproRole.ADMIN)


@pytest.fixture
def secretary_user(db):  # noqa: ARG001
    """Return a HopRo Secretary user."""
    return create_hopro_user("BSR-SEC-01", HoproRole.SECRETARY)


@pytest.fixture
def chair_user(db):  # noqa: ARG001
    """Return a HopRo Chair user."""
    return create_hopro_user("BSR-CHAIR-01", HoproRole.CHAIR)


@pytest.fixture
def participant_user(db):  # noqa: ARG001
    """Return a HopRo Participant user."""
    return create_hopro_user("BSR-PART-01", HoproRole.PARTICIPANT)
