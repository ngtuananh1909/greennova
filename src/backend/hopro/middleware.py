"""Middleware enforcing first-login password change across HopRo endpoints."""

from django.conf import settings
from django.http import JsonResponse

from hopro.signals import get_or_create_profile


class ForcePasswordChangeMiddleware:
    """Block HopRo API calls when must_change_password=True except auth control routes."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        prefix = f"/api/{settings.API_VERSION}/hopro/"
        if request.path.startswith(prefix):
            subpath = request.path[len(prefix) :]
            exempt_prefixes = (
                "auth/login/",
                "auth/change-password/",
                "auth/logout/",
                "auth/me/",
                "internal/",
            )
            if not subpath.startswith(exempt_prefixes):
                user = getattr(request, "user", None)
                if user is not None and user.is_authenticated:
                    profile = get_or_create_profile(user)
                    if profile.must_change_password:
                        return JsonResponse(
                            {
                                "error": {
                                    "code": "PASSWORD_CHANGE_REQUIRED",
                                    "message": (
                                        "You must change your temporary password "
                                        "before accessing this resource."
                                    ),
                                    "details": {},
                                }
                            },
                            status=403,
                        )

        return self.get_response(request)
