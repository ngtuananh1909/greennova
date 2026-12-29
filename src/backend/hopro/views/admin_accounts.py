"""Admin Account CRUD and participant directory views for HopRo."""

import secrets
import uuid

from django.core.cache import cache
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import User

from hopro.audit import log_hopro_event
from hopro.exceptions import HoproAPIException, HoproViewMixin
from hopro.models import AuthSource, HoproRole, HoproUserProfile
from hopro.permissions import IsHoproAdmin, IsMeetingCreatorRole
from hopro.serializers.auth import (
    AdminCreateAccountSerializer,
    AdminUpdateAccountSerializer,
    HoproAccountSerializer,
)
from hopro.views.auth import lockout_cache_key


def _generate_temp_password() -> str:
    """Generate a short, readable temporary password (>=8 chars, lowercase, >=1 digit)."""
    digits = "".join(str(secrets.randbelow(10)) for _ in range(4))
    suffix = secrets.choice("abcdefghjkmnpqrstuvwxyz")
    return f"bsr{digits}{suffix}"


class AdminAccountListCreateView(HoproViewMixin, APIView):
    """Admin-only list and creation of Employee ID accounts."""

    permission_classes = [IsHoproAdmin]

    def get(self, request):
        queryset = HoproUserProfile.objects.select_related("user").all()
        q = request.query_params.get("q", "").strip()
        if q:
            queryset = queryset.filter(
                Q(employee_id__icontains=q)
                | Q(user__full_name__icontains=q)
                | Q(department__icontains=q)
                | Q(user__email__icontains=q)
            )
        role = request.query_params.get("role", "").strip()
        if role:
            queryset = queryset.filter(role=role)

        data = HoproAccountSerializer(queryset, many=True).data
        return Response({"results": data, "count": len(data)}, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = AdminCreateAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        employee_id = payload["employee_id"]
        if HoproUserProfile.objects.filter(employee_id=employee_id).exists():
            raise HoproAPIException(
                code="DUPLICATE_EMPLOYEE_ID",
                message="An account with this employee ID already exists.",
                status_code=status.HTTP_409_CONFLICT,
            )

        temp_password = _generate_temp_password()
        email = (payload.get("email") or "").strip() or None
        sub = f"hopro-{uuid.uuid4().hex[:16]}"

        with transaction.atomic():
            user = User(
                sub=sub,
                email=email,
                full_name=payload["full_name"],
                short_name=payload["full_name"].split()[-1] if payload["full_name"] else "",
                is_active=True,
            )
            user.set_password(temp_password)
            user.save()

            profile = HoproUserProfile.objects.create(
                user=user,
                employee_id=employee_id,
                department=payload.get("department", ""),
                role=payload["role"],
                must_change_password=True,
                auth_source=AuthSource.EMPLOYEE_ID,
            )

        log_hopro_event(
            "admin.account.created",
            actor_id=request.user.id,
            target_id=profile.id,
            role=profile.role,
        )

        response_data = HoproAccountSerializer(profile).data
        response_data["temp_password"] = temp_password
        return Response(response_data, status=status.HTTP_201_CREATED)


class AdminAccountDetailView(HoproViewMixin, APIView):
    """Admin-only update, role assignment, and lock/unlock of an account."""

    permission_classes = [IsHoproAdmin]

    def patch(self, request, account_id):
        profile = get_object_or_404(
            HoproUserProfile.objects.select_related("user"),
            id=account_id,
        )
        serializer = AdminUpdateAccountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        user = profile.user
        if "full_name" in payload:
            user.full_name = payload["full_name"]
            user.save(update_fields=["full_name", "updated_at"])

        if "department" in payload:
            profile.department = payload["department"]
        if "role" in payload:
            profile.role = payload["role"]

        unlock_requested = payload.get("unlock", False) or (
            payload.get("is_locked_by_admin") is False
        )
        if "is_locked_by_admin" in payload:
            profile.is_locked_by_admin = payload["is_locked_by_admin"]

        if unlock_requested:
            profile.is_locked_by_admin = False
            profile.failed_login_count = 0
            profile.locked_until = None
            if profile.employee_id:
                cache.delete(lockout_cache_key(profile.employee_id))

        profile.save()
        log_hopro_event(
            "admin.account.updated",
            actor_id=request.user.id,
            target_id=profile.id,
            role=profile.role,
            locked=profile.is_locked_by_admin,
        )
        return Response(HoproAccountSerializer(profile).data, status=status.HTTP_200_OK)


class ParticipantDirectoryView(HoproViewMixin, APIView):
    """Directory lookup for Secretary/Chair when assigning meeting participants."""

    permission_classes = [IsMeetingCreatorRole]

    def get(self, request):
        queryset = HoproUserProfile.objects.select_related("user").exclude(
            role=HoproRole.ADMIN
        )
        q = request.query_params.get("q", "").strip()
        if q:
            queryset = queryset.filter(
                Q(employee_id__icontains=q)
                | Q(user__full_name__icontains=q)
                | Q(department__icontains=q)
            )
        results = [
            {
                "id": str(p.user_id),
                "employee_id": p.employee_id,
                "full_name": p.user.full_name or p.employee_id or str(p.user_id),
                "department": p.department,
                "role": p.role,
            }
            for p in queryset[:50]
        ]
        return Response({"results": results}, status=status.HTTP_200_OK)
