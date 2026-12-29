"""Django application configuration for HopRo."""

from django.apps import AppConfig


class HoproConfig(AppConfig):
    """AppConfig registering signals when Django initializes."""

    default_auto_field = "django.db.models.UUIDField"
    name = "hopro"
    verbose_name = "HopRo Meeting Assistant"

    def ready(self):
        """Connect auth and user provisioning signals."""
        import hopro.signals  # noqa: F401
