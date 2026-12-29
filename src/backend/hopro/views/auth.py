"""Authentication and user preference views for HopRo."""

from datetime import timedelta

from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.hashers import check_password as django_check_password
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from hopro.audit import log_hopro_event
from hopro.constants import LOCKOUT_DURATION_MINUTES, LOCKOUT_MAX_ATTEMPTS
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import AuthSource, HoproUserProfile
from hopro.permissions import IsHoproAuthenticated
from hopro.serializers.auth import (
    ChangePasswordSerializer,
    EmployeeLoginSerializer,
    HoproAccountSerializer,
    PreferencesSerializer,
)
from hopro.signals import get_or_create_profile


def lockout_cache_key(employee_id: str) -> str:
    """Return Redis/cache key tracking failed Employee ID login attempts."""
    return f"hopro:lockout:{employee_id}"


_DUMMY_PASSWORD_HASH: str | None = None


def _run_dummy_password_check(password: str) -> None:
    """Run constant-cost password verification when user profile is absent."""
    global _DUMMY_PASSWORD_HASH
    if _DUMMY_PASSWORD_HASH is None:
        _DUMMY_PASSWORD_HASH = make_password("hopro-dummy-timing-guard")
    django_check_password(password, _DUMMY_PASSWORD_HASH)


def _validate_password_strength(password: str) -> bool:
    """Enforce >= 8 chars, at least one lowercase letter, and at least one digit."""
    return (
        len(password) >= 8
        and any(ch.islower() for ch in password)
        and any(ch.isdigit() for ch in password)
    )


class HoproLoginRateThrottle(SimpleRateThrottle):
    """Lightweight IP-based rate limit protecting /auth/login/."""

    rate = "60/minute"

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": "hopro_login",
            "ident": self.get_ident(request),
        }


class EmployeeLoginView(HoproViewMixin, APIView):
    """Authenticate using Employee ID + password into standard Django session."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [HoproLoginRateThrottle]

    def post(self, request):
        serializer = EmployeeLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        employee_id = serializer.validated_data["employee_id"]
        password = serializer.validated_data["password"]

        now = timezone.now()
        cache_key = lockout_cache_key(employee_id)
        cached_lock = cache.get(cache_key)

        post_commit_error: HoproAPIException | None = None
        cache_payload: tuple[dict, int] | None = None
        audit_event: tuple[str, dict] | None = None
        authenticated_profile: HoproUserProfile | None = None

        with transaction.atomic():
            profile = (
                HoproUserProfile.objects.select_for_update()
                .select_related("user")
                .filter(employee_id=employee_id)
                .first()
            )

            # Check admin lock first
            if profile is not None and profile.is_locked_by_admin:
                audit_event = (
                    "auth.login.blocked_admin_lock",
                    {"actor_id": profile.user_id, "outcome": "failure"},
                )
                post_commit_error = HoproAPIException(
                    code="ACCOUNT_LOCKED",
                    message="Account is locked by an administrator.",
                    status_code=status.HTTP_423_LOCKED,
                    details={"reason": "admin_locked"},
                )
            else:
                # Check active 15-minute cooldown from DB or cache
                locked_until = None
                if profile is not None and profile.locked_until and profile.locked_until > now:
                    locked_until = profile.locked_until
                elif isinstance(cached_lock, dict) and cached_lock.get("locked_until_ts", 0) > now.timestamp():
                    locked_until = timezone.datetime.fromtimestamp(
                        cached_lock["locked_until_ts"], tz=now.tzinfo
                    )

                if locked_until is not None:
                    remaining_seconds = max(1, int((locked_until - now).total_seconds()))
                    post_commit_error = HoproAPIException(
                        code="ACCOUNT_LOCKED",
                        message="Account is temporarily locked due to too many failed attempts.",
                        status_code=status.HTTP_423_LOCKED,
                        details={
                            "locked_until": locked_until.isoformat(),
                            "remaining_seconds": remaining_seconds,
                        },
                    )
                elif profile is None or not profile.user.is_active:
                    _run_dummy_password_check(password)
                    audit_event = ("auth.login.invalid", {"outcome": "failure"})
                    post_commit_error = HoproAPIException(
                        code="INVALID_CREDENTIALS",
                        message="Invalid employee ID or password.",
                        status_code=status.HTTP_401_UNAUTHORIZED,
                    )
                elif not profile.user.check_password(password):
                    # Clear stale lockout counter if previous cooldown has expired
                    if profile.locked_until and profile.locked_until <= now:
                        profile.failed_login_count = 0
                        profile.locked_until = None

                    profile.failed_login_count += 1
                    ttl = LOCKOUT_DURATION_MINUTES * 60
                    if profile.failed_login_count >= LOCKOUT_MAX_ATTEMPTS:
                        locked_until = now + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
                        profile.locked_until = locked_until
                        profile.save(update_fields=["failed_login_count", "locked_until", "updated_at"])
                        cache_payload = (
                            {"attempts": profile.failed_login_count, "locked_until_ts": locked_until.timestamp()},
                            ttl,
                        )
                        audit_event = (
                            "auth.login.lockout",
                            {
                                "actor_id": profile.user_id,
                                "outcome": "failure",
                                "attempts": profile.failed_login_count,
                            },
                        )
                        post_commit_error = HoproAPIException(
                            code="ACCOUNT_LOCKED",
                            message="Too many failed login attempts. Account locked for 15 minutes.",
                            status_code=status.HTTP_423_LOCKED,
                            details={
                                "locked_until": locked_until.isoformat(),
                                "remaining_seconds": ttl,
                            },
                        )
                    else:
                        profile.save(update_fields=["failed_login_count", "locked_until", "updated_at"])
                        cache_payload = (
                            {"attempts": profile.failed_login_count, "locked_until_ts": 0},
                            ttl,
                        )
                        audit_event = (
                            "auth.login.invalid_password",
                            {"actor_id": profile.user_id, "outcome": "failure"},
                        )
                        post_commit_error = HoproAPIException(
                            code="INVALID_CREDENTIALS",
                            message="Invalid employee ID or password.",
                            status_code=status.HTTP_401_UNAUTHORIZED,
                        )
                else:
                    # Successful authentication
                    profile.failed_login_count = 0
                    profile.locked_until = None
                    if profile.auth_source != AuthSource.EMPLOYEE_ID:
                        profile.auth_source = AuthSource.EMPLOYEE_ID
                    profile.save(
                        update_fields=["failed_login_count", "locked_until", "auth_source", "updated_at"]
                    )
                    authenticated_profile = profile

        if cache_payload is not None:
            cache.set(cache_key, cache_payload[0], timeout=cache_payload[1])
        if audit_event is not None:
            log_hopro_event(audit_event[0], **audit_event[1])
        if post_commit_error is not None:
            raise post_commit_error

        assert authenticated_profile is not None
        cache.delete(cache_key)

        login(request, authenticated_profile.user, backend="django.contrib.auth.backends.ModelBackend")
        log_hopro_event(
            "auth.login.success",
            actor_id=authenticated_profile.user_id,
            role=authenticated_profile.role,
        )

        return Response(
            {
                "user": HoproAccountSerializer(authenticated_profile).data,
                "role": authenticated_profile.role,
                "must_change_password": authenticated_profile.must_change_password,
                "font_scale": authenticated_profile.font_scale,
            },
            status=status.HTTP_200_OK,
        )


class ChangePasswordView(HoproViewMixin, APIView):
    """Change current user password and clear must_change_password gate."""

    permission_classes = [IsHoproAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        current_password = serializer.validated_data["current_password"]
        new_password = serializer.validated_data["new_password"]

        if not request.user.check_password(current_password):
            raise HoproAPIException(
                code="INVALID_CREDENTIALS",
                message="Current password is incorrect.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        if not _validate_password_strength(new_password):
            raise HoproAPIException(
                code="WEAK_PASSWORD",
                message="New password must be at least 8 characters and include lowercase letters and a digit.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        request.user.set_password(new_password)
        request.user.save(update_fields=["password"])
        update_session_auth_hash(request, request.user)

        profile = get_or_create_profile(request.user)
        profile.must_change_password = False
        profile.save(update_fields=["must_change_password", "updated_at"])

        log_hopro_event("auth.password.changed", actor_id=request.user.id)
        return Response({"must_change_password": False}, status=status.HTTP_200_OK)


class HoproLogoutView(HoproViewMixin, APIView):
    """Terminate the active Django session."""

    permission_classes = [IsHoproAuthenticated]

    def post(self, request):
        actor_id = request.user.id
        logout(request)
        log_hopro_event("auth.logout", actor_id=actor_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class HoproMeView(HoproViewMixin, APIView):
    """Return authenticated user's HopRo profile metadata."""

    permission_classes = [IsHoproAuthenticated]

    def get(self, request):
        profile = get_or_create_profile(request.user)
        return Response(HoproAccountSerializer(profile).data, status=status.HTTP_200_OK)


class UserPreferencesView(HoproViewMixin, APIView):
    """Update authenticated user's accessibility preferences (font_scale)."""

    permission_classes = [IsHoproAuthenticated]

    def patch(self, request):
        serializer = PreferencesSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        profile = get_or_create_profile(request.user)
        profile.font_scale = serializer.validated_data["font_scale"]
        profile.save(update_fields=["font_scale", "updated_at"])

        log_hopro_event(
            "user.preferences.updated",
            actor_id=request.user.id,
            font_scale=profile.font_scale,
        )
        return Response({"font_scale": profile.font_scale}, status=status.HTTP_200_OK)


_ALLOWED_AVATAR_PREFIXES = (
    "data:image/png;base64,",
    "data:image/jpeg;base64,",
    "data:image/webp;base64,",
)
_MAX_AVATAR_CHARS = 1_500_000


class UserAvatarView(HoproViewMixin, APIView):
    """Persist or clear the authenticated user's cropped avatar data URL."""

    permission_classes = [IsHoproAuthenticated]

    def patch(self, request):
        avatar_data = str(request.data.get("avatar_url") or "").strip()
        if not avatar_data:
            raise HoproAPIException(
                code="VALIDATION_ERROR",
                message="Avatar image data is required.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if not avatar_data.startswith(_ALLOWED_AVATAR_PREFIXES):
            raise HoproAPIException(
                code="INVALID_IMAGE_FORMAT",
                message="Avatar must be a PNG, JPEG, or WebP data URL.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if len(avatar_data) > _MAX_AVATAR_CHARS:
            raise HoproAPIException(
                code="IMAGE_TOO_LARGE",
                message="Avatar image is too large (max ~1 MB after crop).",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        profile = get_or_create_profile(request.user)
        profile.avatar_data = avatar_data
        profile.save(update_fields=["avatar_data", "updated_at"])
        log_hopro_event("user.avatar.updated", actor_id=request.user.id)
        return Response({"avatar_url": profile.avatar_data}, status=status.HTTP_200_OK)

    def delete(self, request):
        profile = get_or_create_profile(request.user)
        profile.avatar_data = ""
        profile.save(update_fields=["avatar_data", "updated_at"])
        log_hopro_event("user.avatar.removed", actor_id=request.user.id)
        return Response({"avatar_url": ""}, status=status.HTTP_200_OK)
