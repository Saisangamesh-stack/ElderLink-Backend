from rest_framework import serializers

from .models import Service


class ServiceSerializer(serializers.ModelSerializer):
    base_price_paise = serializers.IntegerField(read_only=True)

    class Meta:
        model = Service
        fields = [
            "id",
            "name",
            "category",
            "description",
            "base_price",
            "base_price_paise",
            "duration_minutes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "base_price_paise"]
