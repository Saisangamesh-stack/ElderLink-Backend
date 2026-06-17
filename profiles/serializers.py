from rest_framework import serializers

from .models import ElderProfile


class ElderProfileSerializer(serializers.ModelSerializer):
    owner = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = ElderProfile
        fields = [
            "id",
            "owner",
            "name",
            "age",
            "gender",
            "medical_conditions",
            "address",
            "emergency_contact_name",
            "emergency_contact_phone",
            "photo",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "owner", "created_at", "updated_at"]
