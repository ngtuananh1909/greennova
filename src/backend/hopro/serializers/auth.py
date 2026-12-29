"""Serializers for HopRo authentication, preferences, and Admin account CRUD."""

from rest_framework import serializers

from hopro.models import FontScale, HoproRole, HoproUserProfile


class EmployeeLoginSerializer(serializers.Serializer):
    """Validate Employee ID + password login payload."""

    employee_id = serializers.CharField(max_length=64, trim_whitespace=True)
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ChangePasswordSerializer(serializers.Serializer):
    """Validate current and new password fields for forced/voluntary password change."""

    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)


class PreferencesSerializer(serializers.Serializer):
    """Validate user UI accessibility preferences."""

    font_scale = serializers.ChoiceField(choices=FontScale.choices)


class HoproAccountSerializer(serializers.ModelSerializer):
    """Serialize HopRo user account profile joined with core.User identity."""

    user_id = serializers.UUIDField(source="user.id", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True, allow_null=True)
    is_active = serializers.BooleanField(source="user.is_active", read_only=True)
    avatar_url = serializers.CharField(source="avatar_data", read_only=True)

    class Meta:
        model = HoproUserProfile
        fields = [
            "id",
            "user_id",
            "employee_id",
            "full_name",
            "email",
            "department",
            "role",
            "font_scale",
            "avatar_url",
            "must_change_password",
            "failed_login_count",
            "locked_until",
            "is_locked_by_admin",
            "is_active",
            "auth_source",
            "created_at",
        ]


class AdminCreateAccountSerializer(serializers.Serializer):
    """Validate Admin account creation payload."""

    employee_id = serializers.CharField(max_length=64, trim_whitespace=True)
    full_name = serializers.CharField(max_length=100, trim_whitespace=True)
    department = serializers.CharField(max_length=128, required=False, default="", allow_blank=True)
    role = serializers.ChoiceField(choices=HoproRole.choices, default=HoproRole.PARTICIPANT)
    email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)


class AdminUpdateAccountSerializer(serializers.Serializer):
    """Validate Admin account update/lock/unlock payload."""

    full_name = serializers.CharField(max_length=100, required=False, trim_whitespace=True)
    department = serializers.CharField(max_length=128, required=False, allow_blank=True)
    role = serializers.ChoiceField(choices=HoproRole.choices, required=False)
    is_locked_by_admin = serializers.BooleanField(required=False)
    unlock = serializers.BooleanField(required=False, default=False)
