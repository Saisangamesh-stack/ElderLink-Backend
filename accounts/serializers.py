import re

from rest_framework import serializers

from .models import User


PHONE_RE = re.compile(r"^\+?[1-9]\d{9,14}$")


def validate_phone(value: str) -> str:
    value = value.strip()
    if not PHONE_RE.match(value):
        raise serializers.ValidationError("Enter a valid phone number (E.164 format).")
    return value


class OTPRequestSerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=15)

    def validate_phone(self, value):
        return validate_phone(value)


class OTPVerifySerializer(serializers.Serializer):
    phone = serializers.CharField(max_length=15)
    otp = serializers.CharField(min_length=6, max_length=6)

    def validate_phone(self, value):
        return validate_phone(value)


class EmailOTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class EmailOTPVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(min_length=6, max_length=6)


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "phone", "email", "name", "role", "date_joined"]
        read_only_fields = ["id", "phone", "email", "role", "date_joined"]


class UserMeSerializer(serializers.ModelSerializer):
    """Allows customers/caretakers to update their own name and push notification token."""

    class Meta:
        model = User
        fields = ["id", "phone", "email", "name", "role", "push_token", "date_joined"]
        read_only_fields = ["id", "phone", "email", "role", "date_joined"]
