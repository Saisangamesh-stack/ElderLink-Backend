"""
Tests for:
- Booking creation and ownership
- Booking state machine (valid + invalid transitions)
- Caretaker and admin permission enforcement
- Booking updates
"""
import pytest
from datetime import timedelta

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.tests.factories import UserFactory
from bookings.models import Booking, BookingStatus
from bookings.state_machine import validate_transition
from bookings.tests.factories import BookingFactory, ServiceFactory
from profiles.tests.factories import ElderProfileFactory


# ── State Machine Unit Tests ──────────────────────────────────────────────────

class TestStateMachine:
    def test_valid_pending_to_confirmed(self):
        validate_transition(BookingStatus.PENDING, BookingStatus.CONFIRMED, "admin")

    def test_valid_caretaker_assigned_to_in_progress(self):
        validate_transition(BookingStatus.ASSIGNED, BookingStatus.IN_PROGRESS, "caretaker")

    def test_invalid_pending_to_completed(self):
        with pytest.raises(ValidationError):
            validate_transition(BookingStatus.PENDING, BookingStatus.COMPLETED, "admin")

    def test_caretaker_cannot_confirm(self):
        with pytest.raises(ValidationError):
            validate_transition(BookingStatus.PENDING, BookingStatus.CONFIRMED, "caretaker")

    def test_completed_is_terminal(self):
        with pytest.raises(ValidationError):
            validate_transition(BookingStatus.COMPLETED, BookingStatus.PENDING, "admin")

    def test_customer_can_cancel_pending(self):
        validate_transition(BookingStatus.PENDING, BookingStatus.CANCELLED, "customer")

    def test_customer_cannot_cancel_in_progress(self):
        with pytest.raises(ValidationError):
            validate_transition(BookingStatus.IN_PROGRESS, BookingStatus.CANCELLED, "customer")

    def test_same_status_noop(self):
        # No error for no-op transition
        validate_transition(BookingStatus.PENDING, BookingStatus.PENDING, "admin")


# ── API Tests ─────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestBookingCreate:
    URL = "/api/v1/bookings/"

    def test_customer_can_create_booking(self, auth_client):
        owner = auth_client._user
        elder = ElderProfileFactory(owner=owner)
        service = ServiceFactory()
        data = {
            "elder": str(elder.pk),
            "service": str(service.pk),
            "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "address": "123 MG Road",
        }
        resp = auth_client.post(self.URL, data)
        assert resp.status_code == 201
        assert resp.data["status"] == BookingStatus.PENDING

    def test_customer_cannot_book_other_elder(self, auth_client):
        elder = ElderProfileFactory()  # different owner
        service = ServiceFactory()
        data = {
            "elder": str(elder.pk),
            "service": str(service.pk),
            "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "address": "123 Road",
        }
        resp = auth_client.post(self.URL, data)
        assert resp.status_code == 403

    def test_amount_auto_set_from_service(self, auth_client):
        owner = auth_client._user
        elder = ElderProfileFactory(owner=owner)
        service = ServiceFactory(base_price="999.00")
        data = {
            "elder": str(elder.pk),
            "service": str(service.pk),
            "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "address": "123 Road",
        }
        resp = auth_client.post(self.URL, data)
        assert resp.status_code == 201
        assert str(resp.data["amount"]) == "999.00"

    def test_caretaker_cannot_create_booking(self, caretaker_client):
        elder = ElderProfileFactory()
        service = ServiceFactory()
        data = {
            "elder": str(elder.pk),
            "service": str(service.pk),
            "scheduled_at": (timezone.now() + timedelta(days=1)).isoformat(),
            "address": "123 Road",
        }
        resp = caretaker_client.post(self.URL, data)
        assert resp.status_code == 403


@pytest.mark.django_db
class TestBookingVisibility:
    URL = "/api/v1/bookings/"

    def test_customer_sees_own_bookings_only(self, auth_client):
        BookingFactory(customer=auth_client._user)
        BookingFactory()  # different customer
        resp = auth_client.get(self.URL)
        assert resp.data["count"] == 1

    def test_caretaker_sees_assigned_bookings_only(self, caretaker_client):
        BookingFactory(caretaker=caretaker_client._user, status=BookingStatus.ASSIGNED)
        BookingFactory()  # not assigned to them
        resp = caretaker_client.get(self.URL)
        assert resp.data["count"] == 1

    def test_admin_sees_all_bookings(self, admin_client):
        BookingFactory()
        BookingFactory()
        resp = admin_client.get(self.URL)
        assert resp.data["count"] == 2


@pytest.mark.django_db
class TestBookingStatusUpdate:
    def status_url(self, pk):
        return f"/api/v1/bookings/{pk}/status/"

    def test_caretaker_advances_to_in_progress(self, caretaker_client):
        booking = BookingFactory(
            caretaker=caretaker_client._user,
            status=BookingStatus.ASSIGNED,
        )
        resp = caretaker_client.patch(self.status_url(booking.pk), {"status": "in_progress"})
        assert resp.status_code == 200
        booking.refresh_from_db()
        assert booking.status == BookingStatus.IN_PROGRESS

    def test_caretaker_cannot_confirm(self, caretaker_client):
        booking = BookingFactory(
            caretaker=caretaker_client._user,
            status=BookingStatus.ASSIGNED,
        )
        resp = caretaker_client.patch(self.status_url(booking.pk), {"status": "confirmed"})
        assert resp.status_code == 400

    def test_admin_can_assign(self, admin_client):
        booking = BookingFactory(status=BookingStatus.CONFIRMED)
        caretaker = UserFactory(role="caretaker")
        resp = admin_client.post(
            f"/api/v1/bookings/{booking.pk}/assign/",
            {"caretaker_id": str(caretaker.pk)},
        )
        assert resp.status_code == 200
        booking.refresh_from_db()
        assert booking.status == BookingStatus.ASSIGNED
        assert booking.caretaker == caretaker

    def test_customer_can_cancel_pending(self, auth_client):
        booking = BookingFactory(customer=auth_client._user, status=BookingStatus.PENDING)
        resp = auth_client.post(f"/api/v1/bookings/{booking.pk}/cancel/")
        assert resp.status_code == 200
        booking.refresh_from_db()
        assert booking.status == BookingStatus.CANCELLED

    def test_update_creates_booking_update_record(self, caretaker_client):
        from bookings.models import BookingUpdate

        booking = BookingFactory(
            caretaker=caretaker_client._user,
            status=BookingStatus.ASSIGNED,
        )
        caretaker_client.patch(self.status_url(booking.pk), {"status": "in_progress", "note": "On the way"})
        update = BookingUpdate.objects.filter(booking=booking).first()
        assert update is not None
        assert update.status_changed_to == BookingStatus.IN_PROGRESS
