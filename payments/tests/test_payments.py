"""
Tests for payment flow:
- Create order (mocked Razorpay)
- Verify with valid signature
- Reject invalid signature
- Webhook idempotency
"""
import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

import pytest
from django.conf import settings
from django.core import mail

from bookings.models import BookingStatus
from bookings.tests.factories import BookingFactory
from payments.models import Payment, PaymentStatus


def _make_signature(order_id: str, payment_id: str) -> str:
    return hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode(),
        f"{order_id}|{payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()


MOCK_ORDER = {
    "id": "order_test_123",
    "entity": "order",
    "amount": 50000,
    "currency": "INR",
    "receipt": "test_receipt",
}


@pytest.mark.django_db
class TestCreateOrder:
    URL = "/api/v1/payments/create-order/"

    @patch("payments.views._razorpay_client")
    def test_creates_order_and_payment_row(self, mock_client, auth_client):
        mock_client.return_value.order.create.return_value = MOCK_ORDER
        booking = BookingFactory(customer=auth_client._user, status=BookingStatus.PENDING)
        resp = auth_client.post(self.URL, {"booking_id": str(booking.pk)})
        assert resp.status_code == 201
        assert resp.data["order_id"] == "order_test_123"
        assert Payment.objects.filter(booking=booking).exists()

    @patch("payments.views._razorpay_client")
    def test_idempotent_for_existing_pending_payment(self, mock_client, auth_client):
        mock_client.return_value.order.create.return_value = MOCK_ORDER
        booking = BookingFactory(customer=auth_client._user, status=BookingStatus.PENDING)
        # Create first
        auth_client.post(self.URL, {"booking_id": str(booking.pk)})
        # Second call must not call razorpay again
        resp = auth_client.post(self.URL, {"booking_id": str(booking.pk)})
        assert resp.status_code == 200
        assert mock_client.return_value.order.create.call_count == 1

    def test_cannot_order_for_other_customer_booking(self, auth_client):
        other_booking = BookingFactory(status=BookingStatus.PENDING)
        resp = auth_client.post(self.URL, {"booking_id": str(other_booking.pk)})
        assert resp.status_code == 400  # serializer validation fail


@pytest.mark.django_db
class TestVerifyPayment:
    URL = "/api/v1/payments/verify/"

    def _create_payment(self, booking):
        return Payment.objects.create(
            booking=booking,
            razorpay_order_id="order_test_abc",
            amount=booking.amount_paise,
        )

    def test_valid_signature_confirms_booking(self, auth_client, settings):
        settings.RAZORPAY_KEY_SECRET = "test_secret"
        booking = BookingFactory(customer=auth_client._user, status=BookingStatus.PENDING)
        payment = self._create_payment(booking)

        sig = _make_signature("order_test_abc", "pay_test_xyz")
        resp = auth_client.post(
            self.URL,
            {
                "razorpay_order_id": "order_test_abc",
                "razorpay_payment_id": "pay_test_xyz",
                "razorpay_signature": sig,
            },
        )
        assert resp.status_code == 200
        payment.refresh_from_db()
        assert payment.status == PaymentStatus.PAID
        booking.refresh_from_db()
        assert booking.status == BookingStatus.CONFIRMED

    def test_valid_signature_sends_confirmation_email(self, auth_client, settings):
        settings.RAZORPAY_KEY_SECRET = "test_secret"
        auth_client._user.email = "customer@example.com"
        auth_client._user.save(update_fields=["email"])
        booking = BookingFactory(customer=auth_client._user, status=BookingStatus.PENDING)
        self._create_payment(booking)

        sig = _make_signature("order_test_abc", "pay_test_xyz")
        resp = auth_client.post(
            self.URL,
            {
                "razorpay_order_id": "order_test_abc",
                "razorpay_payment_id": "pay_test_xyz",
                "razorpay_signature": sig,
            },
        )
        assert resp.status_code == 200
        assert len(mail.outbox) == 1
        sent = mail.outbox[0]
        assert sent.to == ["customer@example.com"]
        assert booking.service.name in sent.subject

    def test_valid_signature_without_email_sends_nothing(self, auth_client, settings):
        settings.RAZORPAY_KEY_SECRET = "test_secret"
        assert auth_client._user.email is None
        booking = BookingFactory(customer=auth_client._user, status=BookingStatus.PENDING)
        self._create_payment(booking)

        sig = _make_signature("order_test_abc", "pay_test_xyz")
        resp = auth_client.post(
            self.URL,
            {
                "razorpay_order_id": "order_test_abc",
                "razorpay_payment_id": "pay_test_xyz",
                "razorpay_signature": sig,
            },
        )
        assert resp.status_code == 200
        assert len(mail.outbox) == 0

    def test_invalid_signature_is_rejected(self, auth_client):
        booking = BookingFactory(customer=auth_client._user, status=BookingStatus.PENDING)
        self._create_payment(booking)
        resp = auth_client.post(
            self.URL,
            {
                "razorpay_order_id": "order_test_abc",
                "razorpay_payment_id": "pay_test_xyz",
                "razorpay_signature": "bad_signature",
            },
        )
        assert resp.status_code == 400

    def test_other_user_cannot_verify(self, auth_client, api_client, user_factory):
        from rest_framework_simplejwt.tokens import RefreshToken

        other_user = user_factory()
        booking = BookingFactory(customer=other_user, status=BookingStatus.PENDING)
        self._create_payment(booking)

        # auth_client is a different customer
        resp = auth_client.post(
            self.URL,
            {
                "razorpay_order_id": "order_test_abc",
                "razorpay_payment_id": "pay_xyz",
                "razorpay_signature": "sig",
            },
        )
        assert resp.status_code in (400, 403, 404)


@pytest.mark.django_db
class TestWebhook:
    URL = "/api/v1/payments/webhook/"

    def _webhook_sig(self, body: bytes) -> str:
        return hmac.new(
            settings.RAZORPAY_WEBHOOK_SECRET.encode(),
            body,
            hashlib.sha256,
        ).hexdigest()

    def test_valid_captured_event_confirms_payment(self, api_client, settings):
        settings.RAZORPAY_WEBHOOK_SECRET = "wh_secret"
        booking = BookingFactory(status=BookingStatus.PENDING)
        payment = Payment.objects.create(
            booking=booking,
            razorpay_order_id="order_wh_1",
            amount=50000,
        )

        payload = {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_wh_001",
                        "order_id": "order_wh_1",
                    }
                }
            },
        }
        body = json.dumps(payload).encode()
        sig = self._webhook_sig(body)

        resp = api_client.post(
            self.URL,
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sig,
        )
        assert resp.status_code == 200
        payment.refresh_from_db()
        assert payment.status == PaymentStatus.PAID

    def test_invalid_webhook_signature_rejected(self, api_client):
        body = b'{"event": "payment.captured"}'
        resp = api_client.post(
            self.URL,
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE="bad_sig",
        )
        assert resp.status_code == 400

    def test_webhook_idempotent_for_already_paid(self, api_client, settings):
        settings.RAZORPAY_WEBHOOK_SECRET = "wh_secret"
        booking = BookingFactory(status=BookingStatus.CONFIRMED)
        payment = Payment.objects.create(
            booking=booking,
            razorpay_order_id="order_wh_2",
            razorpay_payment_id="pay_wh_002",
            amount=50000,
            status=PaymentStatus.PAID,
        )

        payload = {
            "event": "payment.captured",
            "payload": {"payment": {"entity": {"id": "pay_wh_002", "order_id": "order_wh_2"}}},
        }
        body = json.dumps(payload).encode()
        sig = self._webhook_sig(body)

        resp = api_client.post(
            self.URL,
            data=body,
            content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sig,
        )
        assert resp.status_code == 200
        payment.refresh_from_db()
        assert payment.status == PaymentStatus.PAID  # unchanged
