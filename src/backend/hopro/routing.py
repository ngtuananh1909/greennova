"""WebSocket URL routing for HopRo live meetings."""

from django.urls import re_path

from hopro.consumers import LiveTranscriptConsumer

websocket_urlpatterns = [
    re_path(
        r"^ws/hopro/meetings/(?P<meeting_id>[0-9a-fA-F-]+)/live/$",
        LiveTranscriptConsumer.as_asgi(),
    ),
]
