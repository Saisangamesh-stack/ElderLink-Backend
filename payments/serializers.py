from rest_framework import serializers

from .models import Payment


class CreateOrderSerializer(serializers.Serializer):
    booking_id = serializers.UUIDField()

    def validate_booking_id(self, value):
        from bookings.models import Booking, BookingStatus

        user = self.context["request"].user
        try:
            booking = Booking.objects.get(pk=value, customer=user)
        except Booking.DoesNotExist:
            raise serializers.ValidationError("Booking not found.")

        if booking.status not in (BookingStatus.PENDING,):
            raise serializers.ValidationError(
                "Payment can only be initiated for pending bookings."
            )

        if hasattr(booking, "payment") and booking.payment.status == "paid":
            raise serializers.ValidationError("This booking is already paid.")

        return booking


class VerifyPaymentSerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField()
    razorpay_payment_id = serializers.CharField()
    razorpay_signature = serializers.CharField()


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "booking",
            "razorpay_order_id",
            "razorpay_payment_id",
            "amount",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
