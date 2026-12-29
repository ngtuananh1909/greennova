"""RBAC permission classes and content-isolation guards for HopRo."""

from rest_framework import permissions, status

from hopro.exceptions import HoproAPIException
from hopro.models import HoproRole, MeetingParticipant
from hopro.signals import get_or_create_profile


def _get_role(user) -> str:
    profile = get_or_create_profile(user)
    return profile.role


def check_meeting_content_access(user, meeting) -> None:
    """Verify explicit membership or raise 403 ADMIN_CONTENT_ISOLATION / FORBIDDEN."""
    if not user or not user.is_authenticated:
        raise HoproAPIException(
            code="UNAUTHENTICATED",
            message="Authentication credentials were not provided.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if meeting.chair_id == user.id or meeting.secretary_id == user.id:
        return

    if MeetingParticipant.objects.filter(meeting=meeting, user=user).exists():
        return

    if _get_role(user) == HoproRole.ADMIN:
        raise HoproAPIException(
            code="ADMIN_CONTENT_ISOLATION",
            message="Admin accounts cannot access meeting content without explicit invitation.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    raise HoproAPIException(
        code="FORBIDDEN",
        message="You do not have access to this meeting.",
        status_code=status.HTTP_403_FORBIDDEN,
    )


class IsHoproAuthenticated(permissions.BasePermission):
    """Allow only authenticated HopRo users."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)


class IsHoproAdmin(IsHoproAuthenticated):
    """Allow only users with HoproRole.ADMIN."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return _get_role(request.user) == HoproRole.ADMIN


class IsMeetingCreatorRole(IsHoproAuthenticated):
    """Allow Secretary or Chair users to create meetings."""

    def has_permission(self, request, view):
        if not super().has_permission(request, view):
            return False
        return _get_role(request.user) in (HoproRole.SECRETARY, HoproRole.CHAIR)


class HasMeetingContentAccess(IsHoproAuthenticated):
    """Object-level check enforcing meeting membership & Admin content isolation."""

    def has_object_permission(self, request, view, obj):
        meeting = obj.meeting if hasattr(obj, "meeting") else obj
        check_meeting_content_access(request.user, meeting)
        return True


class IsMeetingSecretary(IsHoproAuthenticated):
    """Allow only the assigned Secretary of the meeting."""

    def has_object_permission(self, request, view, obj):
        meeting = obj.meeting if hasattr(obj, "meeting") else obj
        if _get_role(request.user) == HoproRole.ADMIN and not (
            MeetingParticipant.objects.filter(meeting=meeting, user=request.user).exists()
        ):
            raise HoproAPIException(
                code="ADMIN_CONTENT_ISOLATION",
                message="Admin accounts cannot access meeting content.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return meeting.secretary_id == request.user.id


class IsMeetingChair(IsHoproAuthenticated):
    """Allow only the assigned Chair of the meeting."""

    def has_object_permission(self, request, view, obj):
        meeting = obj.meeting if hasattr(obj, "meeting") else obj
        if _get_role(request.user) == HoproRole.ADMIN and not (
            MeetingParticipant.objects.filter(meeting=meeting, user=request.user).exists()
        ):
            raise HoproAPIException(
                code="ADMIN_CONTENT_ISOLATION",
                message="Admin accounts cannot access meeting content.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return meeting.chair_id == request.user.id
