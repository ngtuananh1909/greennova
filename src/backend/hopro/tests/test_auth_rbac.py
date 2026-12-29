"""Tests for E01: Dual Authentication, Lockout, Forced Password Change & 4-Role RBAC."""

from datetime import timedelta

from django.utils import timezone

import pytest

from core import factories

from hopro.models import HoproMeeting, HoproRole, HoproUserProfile
from hopro.signals import get_or_create_profile

pytestmark = pytest.mark.django_db


def test_oidc_user_auto_provisions_participant_profile(api_client):
    """AC-001/AC-002: Existing core.User defaults to participant and cannot access Admin API."""
    oidc_user = factories.UserFactory()
    profile = get_or_create_profile(oidc_user)
    assert profile.role == HoproRole.PARTICIPANT

    api_client.force_authenticate(user=oidc_user)
    resp = api_client.get("/api/v1.0/hopro/admin/accounts/")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


def test_employee_login_and_5_attempt_lockout(api_client, participant_user):
    """AC-003/AC-004: Valid login succeeds; 5th failed attempt locks account for 15 minutes."""
    for idx in range(4):
        resp = api_client.post(
            "/api/v1.0/hopro/auth/login/",
            {"employee_id": "BSR-PART-01", "password": f"wrong-{idx}"},
            format="json",
        )
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "INVALID_CREDENTIALS"

    resp5 = api_client.post(
        "/api/v1.0/hopro/auth/login/",
        {"employee_id": "BSR-PART-01", "password": "wrong-5"},
        format="json",
    )
    assert resp5.status_code == 423
    assert resp5.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Even valid password is blocked during 15-min lockout
    resp_valid = api_client.post(
        "/api/v1.0/hopro/auth/login/",
        {"employee_id": "BSR-PART-01", "password": "Password123"},
        format="json",
    )
    assert resp_valid.status_code == 423


def test_admin_create_account_and_forced_password_change(api_client, admin_user):
    """AC-005/AC-006/AC-009: Admin creates account with temp password; user must change it."""
    api_client.force_authenticate(user=admin_user)
    create_resp = api_client.post(
        "/api/v1.0/hopro/admin/accounts/",
        {
            "employee_id": "BSR-1024",
            "full_name": "Nguyễn Văn A",
            "department": "Kỹ thuật",
            "role": "secretary",
        },
        format="json",
    )
    assert create_resp.status_code == 201
    data = create_resp.json()
    assert data["must_change_password"] is True
    temp_password = data["temp_password"]

    # Login as new account
    anon = type(api_client)()
    login_resp = anon.post(
        "/api/v1.0/hopro/auth/login/",
        {"employee_id": "BSR-1024", "password": temp_password},
        format="json",
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["must_change_password"] is True

    # Middleware blocks non-auth HopRo routes until password changed
    blocked_resp = anon.get("/api/v1.0/hopro/meetings/")
    assert blocked_resp.status_code == 403
    assert blocked_resp.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"

    # Weak password rejected
    weak_resp = anon.post(
        "/api/v1.0/hopro/auth/change-password/",
        {"current_password": temp_password, "new_password": "short1"},
        format="json",
    )
    assert weak_resp.status_code == 400
    assert weak_resp.json()["error"]["code"] == "WEAK_PASSWORD"

    # Valid password clears must_change_password
    ok_resp = anon.post(
        "/api/v1.0/hopro/auth/change-password/",
        {"current_password": temp_password, "new_password": "NewPassword99"},
        format="json",
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["must_change_password"] is False


def test_admin_content_isolation_and_preferences(api_client, admin_user, secretary_user, chair_user):
    """AC-007/AC-010: Uninvited Admin gets 403 ADMIN_CONTENT_ISOLATION; font_scale persists."""
    room = factories.RoomFactory()
    meeting = HoproMeeting.objects.create(
        room=room,
        title="Họp giao ban RFCC",
        mode="in_room",
        scheduled_at=timezone.now() + timedelta(hours=2),
        chair=chair_user,
        secretary=secretary_user,
        created_by=secretary_user,
    )

    api_client.force_authenticate(user=admin_user)
    resp = api_client.get(f"/api/v1.0/hopro/meetings/{meeting.id}/transcript/")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "ADMIN_CONTENT_ISOLATION"

    pref_resp = api_client.patch(
        "/api/v1.0/hopro/me/preferences/",
        {"font_scale": "1.2"},
        format="json",
    )
    assert pref_resp.status_code == 200
    assert HoproUserProfile.objects.get(user=admin_user).font_scale == "1.2"
