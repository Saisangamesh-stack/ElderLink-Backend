from rest_framework import serializers

from profiles.models import ElderProfile

from .models import Booking, BookingStatus, BookingUpdate


class ElderSummarySerializer(serializers.ModelSerializer):
    """Trimmed elder info for caretaker job-detail screens (caretakers have no direct /elders/ access)."""

    class Meta:
        model = ElderProfile
        fields = [
            "name",
            "age",
            "gender",
            "medical_conditions",
            "emergency_contact_name",
            "emergency_contact_phone",
            "photo",
        ]
        read_only_fields = fields


class BookingUpdateSerializer(serializers.ModelSerializer):
    author_phone = serializers.CharField(source="author.phone", read_only=True)

    class Meta:
        model = BookingUpdate
        fields = ["id", "booking", "author", "author_phone", "note", "status_changed_to", "photo", "created_at"]
        read_only_fields = ["id", "booking", "author", "author_phone", "created_at"]


class BookingSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)
    elder_name = serializers.CharField(source="elder.name", read_only=True)
    elder_detail = ElderSummarySerializer(source="elder", read_only=True)
    caretaker_phone = serializers.CharField(source="caretaker.phone", read_only=True, allow_null=True)

    class Meta:
        model = Booking
        fields = [
            "id",
            "customer",
            "elder",
            "service",
            "service_name",
            "elder_name",
            "elder_detail",
            "caretaker",
            "caretaker_phone",
            "status",
            "scheduled_at",
            "address",
            "notes",
            "amount",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "customer", "caretaker", "status", "amount", "created_at", "updated_at"]

    def validate(self, attrs):
        # Prevent booking inactive services
        service = attrs.get("service") or (self.instance and self.instance.service)
        if service and not service.is_active:
            raise serializers.ValidationError({"service": "This service is currently unavailable."})
        return attrs

    def create(self, validated_data):
        service = validated_data["service"]
        validated_data.setdefault("amount", service.base_price)
        return super().create(validated_data)


class BookingCreateSerializer(BookingSerializer):
    """Used for POST — customer sets elder/service/scheduled_at/address/notes."""

    class Meta(BookingSerializer.Meta):
        read_only_fields = ["id", "customer", "caretaker", "status", "amount", "created_at", "updated_at"]


class BookingStatusUpdateSerializer(serializers.Serializer):
    """Used by caretaker/admin PATCH to change booking status."""

    status = serializers.ChoiceField(choices=BookingStatus.choices)
    note = serializers.CharField(required=False, allow_blank=True)


class AssignCaretakerSerializer(serializers.Serializer):
    caretaker_id = serializers.UUIDField()

    def validate_caretaker_id(self, value):
        from accounts.models import Role, User

        try:
            user = User.objects.get(pk=value, role=Role.CARETAKER, is_active=True)
        except User.DoesNotExist:
            raise serializers.ValidationError("No active caretaker found with this ID.")
        return user
