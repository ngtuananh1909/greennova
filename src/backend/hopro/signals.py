"""Signals for HopRo profile auto-provisioning on OIDC and standard logins."""

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from hopro.models import AuthSource, HoproRole, HoproUserProfile


def get_or_create_profile(user, auth_source: str = AuthSource.OIDC) -> HoproUserProfile:
    """Return existing HoproUserProfile or auto-provision a default participant profile."""
    profile, _ = HoproUserProfile.objects.get_or_create(
        user=user,
        defaults={
            "role": HoproRole.PARTICIPANT,
            "auth_source": auth_source,
        },
    )
    return profile


@receiver(user_logged_in)
def ensure_profile_on_login(sender, request, user, **kwargs):  # noqa: ARG001
    """Ensure every user signing in (including Keycloak OIDC) has a HoproUserProfile."""
    if user and getattr(user, "is_authenticated", False):
        get_or_create_profile(user, auth_source=AuthSource.OIDC)
