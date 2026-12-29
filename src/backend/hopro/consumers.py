"""Django Channels WebSocket consumer for live meeting transcripts (SPEC-E05)."""

import json
import uuid

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from hopro.models import HoproMeeting, HoproUserProfile, MeetingParticipant


class LiveTranscriptConsumer(AsyncWebsocketConsumer):
    """Push live ASR segments, marked words, conclusions, and status updates."""

    async def connect(self):
        self.meeting_id = str(self.scope["url_route"]["kwargs"]["meeting_id"])
        self.group_name = f"hopro_meeting_{self.meeting_id}"
        user = self.scope.get("user")

        authorized = await self._is_authorized(user, self.meeting_id)
        if not authorized:
            await self.accept()
            await self.close(code=4403)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):  # noqa: ARG002
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data=None, bytes_data=None):  # noqa: ARG002
        if not text_data:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            return
        if payload.get("type") == "ping":
            await self.send(text_data=json.dumps({"type": "pong", "payload": {}}))

    async def hopro_broadcast(self, event):
        """Forward group-sent HopRo live meeting events to the WebSocket client."""
        await self.send(text_data=json.dumps(event["event"], ensure_ascii=False))

    @database_sync_to_async
    def _is_authorized(self, user, meeting_id: str) -> bool:
        if not user or not user.is_authenticated or not getattr(user, "is_active", True):
            return False
        try:
            meeting_uuid = uuid.UUID(str(meeting_id))
        except (ValueError, TypeError):
            return False
        profile = HoproUserProfile.objects.filter(user=user).first()
        if profile is not None and profile.must_change_password:
            return False
        meeting = HoproMeeting.objects.filter(id=meeting_uuid).first()
        if meeting is None:
            return False
        if meeting.chair_id == user.id or meeting.secretary_id == user.id:
            return True
        return MeetingParticipant.objects.filter(meeting=meeting, user=user).exists()
