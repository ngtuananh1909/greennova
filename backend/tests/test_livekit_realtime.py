"""Focused unit tests for LiveKit realtime service helpers (LK-01 through LK-07)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from livekit import api as livekit_api
from livekit.protocol import models as lk_models

from app.core.config import Settings
from app.services.livekit import (
    LiveKitParticipantNotFoundError,
    LiveKitServiceError,
    LiveKitTrackNotFoundError,
    extract_livekit_auth_token,
    get_livekit_internal_url,
    lower_all_livekit_hands,
    mute_livekit_participant_track,
    remove_livekit_participant,
    sync_livekit_room_metadata,
    toggle_livekit_hand,
    update_livekit_participant,
)


def _make_settings() -> Settings:
    return Settings(
        LIVEKIT_API_URL="http://localhost:17880",
        LIVEKIT_INTERNAL_URL="http://livekit:7880",
        LIVEKIT_API_KEY="devkey",
        LIVEKIT_API_SECRET="secret",
    )


def _make_mock_lk() -> MagicMock:
    lk = MagicMock()
    lk.room = MagicMock()
    lk.room.get_participant = AsyncMock()
    lk.room.list_participants = AsyncMock()
    lk.room.list_rooms = AsyncMock()
    lk.room.update_participant = AsyncMock()
    lk.room.mute_published_track = AsyncMock()
    lk.room.remove_participant = AsyncMock()
    lk.room.update_room_metadata = AsyncMock()
    lk.aclose = AsyncMock()
    return lk


def _not_found_err() -> livekit_api.TwirpError:
    return livekit_api.TwirpError(
        code=livekit_api.TwirpErrorCode.NOT_FOUND,
        msg="participant does not exist",
        status=404,
    )


def test_extract_livekit_auth_token_accepts_x_livekit_token_and_bearer() -> None:
    # Exact scheme sent by frontend getLiveKitAuthHeaders.ts
    assert extract_livekit_auth_token("X-LiveKit-Token eyJabc.def.ghi") == "eyJabc.def.ghi"
    assert extract_livekit_auth_token("x-livekit-token eyJabc.def.ghi") == "eyJabc.def.ghi"
    # Backward-compatible Bearer scheme
    assert extract_livekit_auth_token("Bearer eyJabc.def.ghi") == "eyJabc.def.ghi"
    # Rejects missing, empty, or unrelated schemes
    assert extract_livekit_auth_token("") is None
    assert extract_livekit_auth_token(None) is None
    assert extract_livekit_auth_token("X-LiveKit-Token   ") is None
    assert extract_livekit_auth_token("Basic dXNlcjpwYXNz") is None


def test_internal_url_prefers_livekit_internal_url_over_browser_url() -> None:
    cfg = _make_settings()
    assert get_livekit_internal_url(cfg) == "http://livekit:7880"
    cfg_fallback = Settings(
        LIVEKIT_API_URL="http://localhost:17880",
        LIVEKIT_INTERNAL_URL="",
        LIVEKIT_API_KEY="devkey",
        LIVEKIT_API_SECRET="secret",
    )
    assert get_livekit_internal_url(cfg_fallback) == "http://localhost:17880"


@pytest.mark.anyio
async def test_toggle_hand_raise_duplicate_and_lower() -> None:
    cfg = _make_settings()
    lk = _make_mock_lk()

    # 1. Initial raise sets a UTC ISO timestamp
    lk.room.get_participant.return_value = SimpleNamespace(
        identity="user-1",
        state=lk_models.ParticipantInfo.State.ACTIVE,
        attributes={"color": "hsl(10, 60%, 40%)", "room_role": "member"},
    )
    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk) as ctor:
        res1 = await toggle_livekit_hand("room-1", "user-1", raised=True, settings=cfg)
        assert res1["raised"] is True
        assert res1["hand_raised_at"]
        assert ctor.call_args.kwargs["url"] == "http://livekit:7880"
        req = lk.room.update_participant.call_args.args[0]
        assert req.attributes["handRaisedAt"] == res1["hand_raised_at"]
        lk.aclose.assert_awaited_once()

    # 2. Duplicate raise preserves existing timestamp (queue position)
    existing_ts = "2027-01-01T10:00:00+00:00"
    lk2 = _make_mock_lk()
    lk2.room.get_participant.return_value = SimpleNamespace(
        identity="user-1",
        state=lk_models.ParticipantInfo.State.ACTIVE,
        attributes={"handRaisedAt": existing_ts, "room_role": "member"},
    )
    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk2):
        res2 = await toggle_livekit_hand("room-1", "user-1", raised=True, settings=cfg)
        assert res2["hand_raised_at"] == existing_ts

    # 3. Lower hand clears handRaisedAt to empty string
    lk3 = _make_mock_lk()
    lk3.room.get_participant.return_value = SimpleNamespace(
        identity="user-1",
        state=lk_models.ParticipantInfo.State.ACTIVE,
        attributes={"handRaisedAt": existing_ts},
    )
    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk3):
        res3 = await toggle_livekit_hand("room-1", "user-1", raised=False, settings=cfg)
        assert res3["raised"] is False
        assert res3["hand_raised_at"] == ""
        req3 = lk3.room.update_participant.call_args.args[0]
        assert req3.attributes["handRaisedAt"] == ""


@pytest.mark.anyio
async def test_toggle_hand_disconnected_or_missing_raises_not_found() -> None:
    cfg = _make_settings()
    lk = _make_mock_lk()
    lk.room.get_participant.side_effect = _not_found_err()
    with (
        patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk),
        pytest.raises(LiveKitParticipantNotFoundError),
    ):
        await toggle_livekit_hand("room-1", "ghost", raised=True, settings=cfg)
    lk.aclose.assert_awaited_once()


@pytest.mark.anyio
async def test_lower_all_hands_targets_only_raised_and_handles_disconnects() -> None:
    cfg = _make_settings()
    lk = _make_mock_lk()
    lk.room.list_participants.return_value = SimpleNamespace(
        participants=[
            SimpleNamespace(
                identity="p-raised-1",
                state=lk_models.ParticipantInfo.State.ACTIVE,
                attributes={"handRaisedAt": "2027-01-01T10:00:00Z"},
            ),
            SimpleNamespace(
                identity="p-not-raised",
                state=lk_models.ParticipantInfo.State.ACTIVE,
                attributes={"room_role": "member"},
            ),
            SimpleNamespace(
                identity="p-left-midflight",
                state=lk_models.ParticipantInfo.State.ACTIVE,
                attributes={"handRaisedAt": "2027-01-01T10:01:00Z"},
            ),
        ]
    )

    async def _update_side_effect(req: livekit_api.UpdateParticipantRequest) -> None:
        if req.identity == "p-left-midflight":
            raise _not_found_err()

    lk.room.update_participant.side_effect = _update_side_effect

    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk):
        res = await lower_all_livekit_hands("room-1", settings=cfg)

    assert res == {
        "lowered": ["p-raised-1"],
        "disconnected": ["p-left-midflight"],
        "failed": [],
    }
    assert lk.room.update_participant.await_count == 2


@pytest.mark.anyio
async def test_mute_participant_only_mutes_microphone_track() -> None:
    cfg = _make_settings()
    lk = _make_mock_lk()
    lk.room.get_participant.return_value = SimpleNamespace(
        identity="p-1",
        state=lk_models.ParticipantInfo.State.ACTIVE,
        tracks=[
            SimpleNamespace(sid="TR_MIC_1", source=lk_models.TrackSource.MICROPHONE),
            SimpleNamespace(sid="TR_SCR_1", source=lk_models.TrackSource.SCREEN_SHARE_AUDIO),
        ],
    )

    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk):
        await mute_livekit_participant_track("room-1", "p-1", "TR_MIC_1", settings=cfg)
        req = lk.room.mute_published_track.call_args.args[0]
        assert req.track_sid == "TR_MIC_1"
        assert req.muted is True

    # Rejects screen share audio track
    lk2 = _make_mock_lk()
    lk2.room.get_participant.return_value = lk.room.get_participant.return_value
    with (
        patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk2),
        pytest.raises(LiveKitTrackNotFoundError),
    ):
        await mute_livekit_participant_track("room-1", "p-1", "TR_SCR_1", settings=cfg)


@pytest.mark.anyio
async def test_remove_participant_and_not_found() -> None:
    cfg = _make_settings()
    lk = _make_mock_lk()
    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk):
        await remove_livekit_participant("room-1", "p-1", settings=cfg)
        lk.room.remove_participant.assert_awaited_once()

    lk2 = _make_mock_lk()
    lk2.room.remove_participant.side_effect = _not_found_err()
    with (
        patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk2),
        pytest.raises(LiveKitParticipantNotFoundError),
    ):
        await remove_livekit_participant("room-1", "p-gone", settings=cfg)


@pytest.mark.anyio
async def test_update_participant_merges_permissions_and_preserves_unrelated_fields() -> None:
    cfg = _make_settings()
    lk = _make_mock_lk()
    lk.room.get_participant.return_value = SimpleNamespace(
        identity="p-1",
        state=lk_models.ParticipantInfo.State.ACTIVE,
        permission=lk_models.ParticipantPermission(
            can_subscribe=True,
            can_publish=True,
            can_publish_data=True,
            can_publish_sources=[
                lk_models.TrackSource.CAMERA,
                lk_models.TrackSource.MICROPHONE,
                lk_models.TrackSource.SCREEN_SHARE,
            ],
        ),
    )

    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk):
        await update_livekit_participant(
            "room-1",
            "p-1",
            permission={"can_publish_sources": ["camera", "microphone"]},
            settings=cfg,
        )
        req = lk.room.update_participant.call_args.args[0]
        assert req.permission.can_subscribe is True
        assert req.permission.can_publish_data is True
        assert list(req.permission.can_publish_sources) == [
            int(lk_models.TrackSource.CAMERA),
            int(lk_models.TrackSource.MICROPHONE),
        ]


@pytest.mark.anyio
async def test_sync_room_metadata_inactive_active_and_failure() -> None:
    cfg = _make_settings()

    # 1. Inactive room returns "inactive" without calling update_room_metadata
    lk_inactive = _make_mock_lk()
    lk_inactive.room.list_rooms.return_value = SimpleNamespace(rooms=[])
    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk_inactive):
        assert await sync_livekit_room_metadata(
            "room-1", access_level="trusted", settings=cfg
        ) == "inactive"
        lk_inactive.room.update_room_metadata.assert_not_awaited()

    # 2. Active room preserves existing metadata keys (e.g. encryption_mode)
    lk_active = _make_mock_lk()
    lk_active.room.list_rooms.return_value = SimpleNamespace(
        rooms=[SimpleNamespace(name="room-1", metadata=json.dumps({"encryption_mode": "none"}))]
    )
    with patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk_active):
        state = await sync_livekit_room_metadata(
            "room-1",
            access_level="public",
            configuration={"everyone_can_mute": False},
            settings=cfg,
        )
        assert state == "synced"
        req = lk_active.room.update_room_metadata.call_args.args[0]
        parsed = json.loads(req.metadata)
        assert parsed == {
            "encryption_mode": "none",
            "access_level": "public",
            "configuration": {"everyone_can_mute": False},
        }

    # 3. LiveKit failure raises LiveKitServiceError (never silent success)
    lk_fail = _make_mock_lk()
    lk_fail.room.list_rooms.side_effect = TimeoutError("timed out")
    with (
        patch("app.services.livekit.livekit_api.LiveKitAPI", return_value=lk_fail),
        pytest.raises(LiveKitServiceError),
    ):
        await sync_livekit_room_metadata("room-1", access_level="trusted", settings=cfg)
