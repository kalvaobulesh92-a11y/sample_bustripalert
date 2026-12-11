"""Serializers for registration, login, profile management, and audit logs."""

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.accounts.models import (
    AuditLog,
    CustomerProfile,
    User,
    UserPreferences,
    UserRole,
    VoiceLanguage,
)


class UserSummarySerializer(serializers.ModelSerializer):
    operator_id = serializers.SerializerMethodField()
    operator_verification_status = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "phone_number",
            "full_name",
            "role",
            "preferred_voice_language",
            "is_verified",
            "is_active",
            "date_joined",
            "operator_id",
            "operator_verification_status",
        ]
        read_only_fields = ["id", "role", "is_verified", "is_active", "date_joined"]

    def get_operator_id(self, obj):
        if obj.role != UserRole.OPERATOR:
            return None
        from apps.fleet.services import ensure_operator_for_user

        return ensure_operator_for_user(obj).id

    def get_operator_verification_status(self, obj):
        if obj.role != UserRole.OPERATOR:
            return None
        from apps.fleet.services import ensure_operator_for_user

        return ensure_operator_for_user(obj).verification_status


class CustomerRegisterSerializer(serializers.ModelSerializer):
    """Public registration serializer. Enforces CUSTOMER role only."""

    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, min_length=8)
    preferred_voice_language = serializers.ChoiceField(
        choices=VoiceLanguage.choices,
        default=VoiceLanguage.ENGLISH,
    )

    class Meta:
        model = User
        fields = [
            "full_name",
            "phone_number",
            "email",
            "password",
            "confirm_password",
            "preferred_voice_language",
        ]

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return normalized

    def validate_phone_number(self, value):
        cleaned = value.strip()
        if User.objects.filter(phone_number=cleaned).exists():
            raise serializers.ValidationError("An account with this phone number already exists.")
        return cleaned

    def validate(self, attrs):
        if attrs.get("password") != attrs.get("confirm_password"):
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        validate_password(attrs["password"])
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        validated_data.pop("confirm_password")
        password = validated_data.pop("password")
        user = User.objects.create_user(
            email=validated_data["email"],
            phone_number=validated_data["phone_number"],
            full_name=validated_data["full_name"],
            password=password,
            role=UserRole.CUSTOMER,
            preferred_voice_language=validated_data.get("preferred_voice_language", VoiceLanguage.ENGLISH),
        )
        CustomerProfile.objects.create(user=user)
        UserPreferences.objects.create(user=user)
        return user


class BusTripTokenObtainPairSerializer(TokenObtainPairSerializer):
    """JWT token serializer embedding role and returning user profile."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["full_name"] = user.full_name
        token["language"] = user.preferred_voice_language
        return token

    def validate(self, attrs):
        if "email" in attrs and isinstance(attrs["email"], str):
            attrs["email"] = attrs["email"].strip().lower()
        data = super().validate(attrs)
        data["user"] = UserSummarySerializer(self.user).data
        return data


class UserProfileSerializer(serializers.ModelSerializer):
    emergency_contact_name = serializers.CharField(
        source="customer_profile.emergency_contact_name", required=False, allow_blank=True
    )
    emergency_contact_phone = serializers.CharField(
        source="customer_profile.emergency_contact_phone", required=False, allow_blank=True
    )
    preferred_alert_mode = serializers.CharField(
        source="customer_profile.preferred_alert_mode", required=False
    )
    default_city_name = serializers.CharField(
        source="customer_profile.default_city_name", required=False
    )
    theme = serializers.CharField(source="preferences.theme", required=False)
    sms_alerts_enabled = serializers.BooleanField(source="preferences.sms_alerts_enabled", required=False)
    call_alerts_enabled = serializers.BooleanField(source="preferences.call_alerts_enabled", required=False)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "phone_number",
            "full_name",
            "role",
            "preferred_voice_language",
            "is_verified",
            "date_joined",
            "emergency_contact_name",
            "emergency_contact_phone",
            "preferred_alert_mode",
            "default_city_name",
            "theme",
            "sms_alerts_enabled",
            "call_alerts_enabled",
        ]
        read_only_fields = ["id", "email", "role", "is_verified", "date_joined"]

    def update(self, instance, validated_data):
        customer_data = validated_data.pop("customer_profile", {})
        pref_data = validated_data.pop("preferences", {})

        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()

        if instance.role == UserRole.CUSTOMER and customer_data:
            profile, _ = CustomerProfile.objects.get_or_create(user=instance)
            for attr, val in customer_data.items():
                setattr(profile, attr, val)
            profile.save()

        if pref_data:
            prefs, _ = UserPreferences.objects.get_or_create(user=instance)
            for attr, val in pref_data.items():
                setattr(prefs, attr, val)
            prefs.save()

        return instance


class AuditLogSerializer(serializers.ModelSerializer):
    actor_email = serializers.CharField(source="actor.email", read_only=True, default=None)

    class Meta:
        model = AuditLog
        fields = ["id", "actor", "actor_email", "action", "target_type", "target_id", "details", "ip_address", "created_at"]
