from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import User


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    phone_number = serializers.RegexField(
        regex=r"^\+[1-9]\d{7,14}$",
        write_only=True,
        error_messages={"invalid": "Enter a phone number with country code, such as +14155552671."},
    )

    class Meta:
        model = User
        fields = (
            "username", "email", "password", "first_name", "last_name",
            "phone_number", "preferred_voice_language",
        )

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "phone_number", "role",
                  "preferred_voice_language", "voice_alerts_enabled", "sms_alerts_enabled")
        read_only_fields = ("id", "username", "role")


class LoginTokenSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        return token
