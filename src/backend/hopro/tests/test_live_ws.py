"""Tests for E05: WebSocket authorization (4403) and live raw-number broadcast."""

from datetime import timedelta

from django.contrib.auth.models import AnonymousUser
from django.utils import timezone

from channels.testing import WebsocketCommunicator
import pytest

from core import factories

from hopro.models import HoproMeeting, MeetingParticipant
from hopro.routing import websocket_urlpatterns
from hopro.views.live_room import broadcast_meeting_event

pytestmark = pytest.mark.django_db(transaction=True)


@pytest.mark.asyncio
async def test_ws_rejects_unauthorized_and_admin_and_streams_to_participant(
    admin_user, chair_user, secretary_user, participant_user
):
    """AC-049/AC-050: Unauthenticated/Admin closed with 4403; participant receives raw numbers."""
    from channels.routing import URLRouter
    from core.models import Room

    room = await Room.objects.acreate(
        name="WS Live Room",
        slug="ws-live-room",
    )
    meeting = await HoproMeeting.objects.acreate(
        room=room,
        title="Họp WS",
        mode="in_room",
        scheduled_at=timezone.now() + timedelta(hours=1),
        chair=chair_user,
        secretary=secretary_user,
        created_by=secretary_user,
    )
    await MeetingParticipant.objects.acreate(
        meeting=meeting,
        user=participant_user,
        meeting_role="participant",
    )

    app = URLRouter(websocket_urlpatterns)

    # 1. Anonymous user -> close 4403
    anon_comm = WebsocketCommunicator(app, f"/ws/hopro/meetings/{meeting.id}/live/")
    anon_comm.scope["user"] = AnonymousUser()
    connected, _ = await anon_comm.connect()
    assert connected is True
    close_msg = await anon_comm.receive_output()
    assert close_msg["type"] == "websocket.close"
    assert close_msg["code"] == 4403

    # 2. Uninvited Admin -> close 4403
    admin_comm = WebsocketCommunicator(app, f"/ws/hopro/meetings/{meeting.id}/live/")
    admin_comm.scope["user"] = admin_user
    await admin_comm.connect()
    close_msg_admin = await admin_comm.receive_output()
    assert close_msg_admin["type"] == "websocket.close"
    assert close_msg_admin["code"] == 4403

    # 3. Invited Participant -> connected and receives raw spoken numbers intact
    part_comm = WebsocketCommunicator(app, f"/ws/hopro/meetings/{meeting.id}/live/")
    part_comm.scope["user"] = participant_user
    connected_ok, _ = await part_comm.connect()
    assert connected_ok is True

    from asgiref.sync import sync_to_async

    await sync_to_async(broadcast_meeting_event)(
        str(meeting.id),
        "segment",
        {"raw_text": "Đạt chín mươi lăm phần trăm.", "final_text": "Đạt chín mươi lăm phần trăm."},
    )
    received = await part_comm.receive_json_from()
    assert received["type"] == "segment"
    assert received["payload"]["final_text"] == "Đạt chín mươi lăm phần trăm."
    await part_comm.disconnect()
