"""Idempotent management command to seed the initial HopRo Admin account."""

import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from hopro.models import AuthSource, HoproRole, HoproUserProfile


class Command(BaseCommand):
    """Create or verify the initial HopRo Admin account so non-tech users can log in and manage accounts via UI."""

    help = "Seed the initial HopRo Admin account (idempotent)."

    def handle(self, *args, **options):
        employee_id = os.environ.get("HOPRO_ADMIN_EMPLOYEE_ID", "admin").strip()
        email = os.environ.get("HOPRO_ADMIN_EMAIL", "admin@bsr.local").strip()
        full_name = os.environ.get("HOPRO_ADMIN_NAME", "Quản trị hệ thống HopRo").strip()
        department = os.environ.get("HOPRO_ADMIN_DEPARTMENT", "Phòng CNTT & An toàn thông tin").strip()
        password = os.environ.get("HOPRO_ADMIN_PASSWORD")

        if not password:
            if settings.DEBUG or getattr(settings, "HOPRO_TEST_MODE", False):
                password = "Admin@123!"  # noqa: S105 - dev/test bootstrap default only
            else:
                raise CommandError(
                    "HOPRO_ADMIN_PASSWORD must be set in non-DEBUG environments."
                )

        existing = HoproUserProfile.objects.filter(employee_id=employee_id).select_related("user").first()
        if existing:
            self.stdout.write(
                self.style.SUCCESS(
                    f"HopRo Admin already exists: {existing.employee_id} ({existing.user.email})"
                )
            )
            return

        user_model = get_user_model()
        user = user_model.objects.filter(email=email).first()
        if user is None:
            user = user_model(email=email, full_name=full_name, is_active=True)
            user.set_password(password)
            user.save()
        elif not user.has_usable_password():
            user.full_name = full_name
            user.is_active = True
            user.set_password(password)
            user.save()

        HoproUserProfile.objects.update_or_create(
            user=user,
            defaults={
                "employee_id": employee_id,
                "department": department,
                "role": HoproRole.ADMIN,
                "auth_source": AuthSource.EMPLOYEE_ID,
                "must_change_password": False,
                "is_locked_by_admin": False,
                "failed_login_count": 0,
                "locked_until": None,
            },
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Created HopRo Admin account: {employee_id} (role=admin, email={email}). "
                "Log in at /login and create additional accounts at /admin/accounts."
            )
        )
