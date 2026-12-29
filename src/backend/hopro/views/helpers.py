"""Shared lookup and room-code helpers for HopRo API views."""

import secrets
import string
import uuid

from django.shortcuts import get_object_or_404

from core.models import Room

from hopro.models import HoproMeeting

_SLUG_CHARS = string.ascii_lowercase


def generate_short_room_slug() -> str:
    """Generate a unique Meet-compatible room slug in 'xxx-xxxx-xxx' format."""
    for _ in range(20):
        part1 = "".join(secrets.choice(_SLUG_CHARS) for _ in range(3))
        part2 = "".join(secrets.choice(_SLUG_CHARS) for _ in range(4))
        part3 = "".join(secrets.choice(_SLUG_CHARS) for _ in range(3))
        candidate = f"{part1}-{part2}-{part3}"
        if not Room.objects.filter(slug=candidate).exists():
            return candidate
    raise RuntimeError("Could not generate a unique room slug after 20 attempts.")


def get_meeting_by_ref(meeting_ref, select_related: tuple[str, ...] = ()) -> HoproMeeting:
    """Resolve a HoproMeeting by either UUID primary key or its core.Room slug."""
    queryset = HoproMeeting.objects.all()
    if select_related:
        queryset = queryset.select_related(*select_related)

    ref_str = str(meeting_ref).strip()
    try:
        parsed_uuid = uuid.UUID(ref_str)
    except ValueError:
        return get_object_or_404(queryset, room__slug=ref_str.lower())
    return get_object_or_404(queryset, id=parsed_uuid)
