"""
Razorpay payment flow:
  1. POST /api/v1/payments/create-order/  → creates Razorpay order + Payment row (pending)
  2. Client completes payment on Razorpay checkout
  3. POST /api/v1/payments/verify/         → server validates signature, marks paid + confirmed
  4. POST /api/v1/payments/webhook/        → async confirmation from Razorpay (idempotent)
"""
import hashlib
import hmac
import json
import logging

import razorpay
from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from bookings.models import Booking, BookingStatus
from bookings.serializers import BookingSerializer
from notifications.email import send_booking_confirmation_email

from .models import Payment, PaymentStatus
from .serializers import CreateOrderSerializer, PaymentSerializer, VerifyPaymentSerializer

logger = logging.getLogger("elderlink.payments")


def _razorpay_client():
    return razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )


def _verify_razorpay_signature(order_id: str, payment_id: str, signature: str) -> bool:
    """Server-side Razorpay signature validation."""
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def _verify_webhook_signature(body: bytes, signature: str) -> bool:
    expected = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


def _confirm_payment(payment: Payment, razorpay_payment_id: str, razorpay_signature: str):
    """Mark payment paid and booking confirmed (idempotent)."""
    if payment.status == PaymentStatus.PAID:
        return  # already processed

    payment.razorpay_payment_id = razorpay_payment_id
    payment.razorpay_signature = razorpay_signature
    payment.status = PaymentStatus.PAID
    payment.save(update_fields=["razorpay_payment_id", "razorpay_signature", "status", "updated_at"])

    booking = payment.booking
    if booking.status == BookingStatus.PENDING:
        booking.status = BookingStatus.CONFIRMED
        booking.save(update_fields=["status", "updated_at"])
        logger.info("Booking %s confirmed after payment %s", booking.id, payment.razorpay_order_id)

        try:
            send_booking_confirmation_email(booking)
        except Exception as exc:
            logger.error("Booking confirmation email failed for %s: %s", booking.id, exc)


class CreateOrderView(APIView):
    """POST /api/v1/payments/create-order/"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CreateOrderSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        booking: Booking = serializer.validated_data["booking_id"]

        # Idempotent: return existing pending payment if already created
        existing = getattr(booking, "payment", None)
        if existing and existing.status == PaymentStatus.PENDING:
            return Response(
                {
                    "order_id": existing.razorpay_order_id,
                    "amount": existing.amount,
                    "currency": "INR",
                    "key_id": settings.RAZORPAY_KEY_ID,
                    "payment": PaymentSerializer(existing).data,
                },
                status=status.HTTP_200_OK,
            )

        amount_paise = booking.amount_paise
        client = _razorpay_client()
        order = client.order.create(
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": str(booking.id)[:40],
                "notes": {
                    "booking_id": str(booking.id),
                    "customer_phone": booking.customer.phone or "",
                },
            }
        )

        payment = Payment.objects.create(
            booking=booking,
            razorpay_order_id=order["id"],
            amount=amount_paise,
        )

        logger.info("Razorpay order %s created for booking %s", order["id"], booking.id)
        return Response(
            {
                "order_id": order["id"],
                "amount": amount_paise,
                "currency": "INR",
                "key_id": settings.RAZORPAY_KEY_ID,
                "payment": PaymentSerializer(payment).data,
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyPaymentView(APIView):
    """POST /api/v1/payments/verify/"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = VerifyPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        order_id = data["razorpay_order_id"]
        payment_id = data["razorpay_payment_id"]
        signature = data["razorpay_signature"]

        try:
            payment = Payment.objects.select_related("booking__customer").get(
                razorpay_order_id=order_id
            )
        except Payment.DoesNotExist:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        # Ownership check — never trust client-reported status
        if payment.booking.customer != request.user and request.user.role != "admin":
            return Response({"detail": "Forbidden."}, status=status.HTTP_403_FORBIDDEN)

        if not _verify_razorpay_signature(order_id, payment_id, signature):
            payment.status = PaymentStatus.FAILED
            payment.save(update_fields=["status", "updated_at"])
            logger.warning("Invalid Razorpay signature for order %s", order_id)
            return Response(
                {"detail": "Payment verification failed. Invalid signature."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        _confirm_payment(payment, payment_id, signature)
        return Response(
            {
                "detail": "Payment verified successfully.",
                "payment": PaymentSerializer(payment).data,
                "booking": BookingSerializer(payment.booking).data,
            },
            status=status.HTTP_200_OK,
        )


@method_decorator(csrf_exempt, name="dispatch")
class RazorpayWebhookView(APIView):
    """
    POST /api/v1/payments/webhook/
    Razorpay sends payment.captured, payment.failed, etc.
    Signature verified with RAZORPAY_WEBHOOK_SECRET — no auth header needed.
    """

    permission_classes = []
    authentication_classes = []

    def post(self, request):
        signature = request.headers.get("X-Razorpay-Signature", "")
        body = request.body

        if not _verify_webhook_signature(body, signature):
            logger.warning("Webhook: invalid signature")
            return Response({"detail": "Invalid signature."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return Response({"detail": "Invalid JSON."}, status=status.HTTP_400_BAD_REQUEST)

        event = payload.get("event")
        logger.info("Razorpay webhook event: %s", event)

        if event == "payment.captured":
            payment_entity = payload["payload"]["payment"]["entity"]
            order_id = payment_entity.get("order_id")
            payment_id = payment_entity.get("id")
            signature = payment_entity.get("signature", "")  # not always present in webhook

            try:
                payment = Payment.objects.select_related("booking").get(
                    razorpay_order_id=order_id
                )
                # Use payment_id as signature stand-in when webhook doesn't carry it
                _confirm_payment(payment, payment_id, signature or "webhook")
            except Payment.DoesNotExist:
                logger.error("Webhook: payment not found for order %s", order_id)

        elif event == "payment.failed":
            order_id = payload["payload"]["payment"]["entity"].get("order_id")
            try:
                payment = Payment.objects.get(razorpay_order_id=order_id)
                if payment.status == PaymentStatus.PENDING:
                    payment.status = PaymentStatus.FAILED
                    payment.save(update_fields=["status", "updated_at"])
                    logger.info("Payment %s marked failed via webhook", order_id)
            except Payment.DoesNotExist:
                pass

        # Always return 200 so Razorpay doesn't retry indefinitely
        return Response({"status": "ok"}, status=status.HTTP_200_OK)
