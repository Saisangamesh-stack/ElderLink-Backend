import logging

from django.conf import settings
from django.utils.module_loading import import_string
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Role
from accounts.permissions import IsAdmin

from .models import Booking, BookingStatus, BookingUpdate
from .serializers import (
    AssignCaretakerSerializer,
    BookingCreateSerializer,
    BookingSerializer,
    BookingStatusUpdateSerializer,
    BookingUpdateSerializer,
)
from .state_machine import validate_transition

logger = logging.getLogger("elderlink.bookings")


def _notifier():
    backend_cls = import_string(settings.NOTIFIER_BACKEND)
    return backend_cls()


class BookingListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/bookings/  — filtered by role
    POST /api/v1/bookings/  — customer creates (status=pending, amount from service.base_price)
    """

    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return BookingCreateSerializer
        return BookingSerializer

    def get_queryset(self):
        user = self.request.user
        qs = (
            Booking.objects.select_related("customer", "elder", "service", "caretaker")
            .prefetch_related("updates")
        )
        if user.role == Role.ADMIN:
            return qs.all()
        if user.role == Role.CUSTOMER:
            return qs.filter(customer=user)
        if user.role == Role.CARETAKER:
            return qs.filter(caretaker=user)
        return Booking.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role != Role.CUSTOMER:
            raise PermissionDenied("Only customers can create bookings.")
        # Ensure the elder belongs to this customer
        elder = serializer.validated_data.get("elder")
        if elder.owner != user:
            raise PermissionDenied("You can only book for your own elder profiles.")
        serializer.save(customer=user)


class BookingDetailView(generics.RetrieveAPIView):
    """GET /api/v1/bookings/{id}/"""

    serializer_class = BookingSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Booking.objects.select_related("customer", "elder", "service", "caretaker")
        if user.role == Role.ADMIN:
            return qs.all()
        if user.role == Role.CUSTOMER:
            return qs.filter(customer=user)
        if user.role == Role.CARETAKER:
            return qs.filter(caretaker=user)
        return Booking.objects.none()


class BookingStatusUpdateView(APIView):
    """
    PATCH /api/v1/bookings/{pk}/status/
    Caretaker or admin changes status through the state machine.
    """

    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        user = request.user
        if user.role not in (Role.CARETAKER, Role.ADMIN):
            raise PermissionDenied("Only caretakers or admins can update booking status.")

        try:
            if user.role == Role.ADMIN:
                booking = Booking.objects.get(pk=pk)
            else:
                booking = Booking.objects.get(pk=pk, caretaker=user)
        except Booking.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = BookingStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        note = serializer.validated_data.get("note", "")

        validate_transition(booking.status, new_status, user.role)

        old_status = booking.status
        booking.status = new_status
        booking.save(update_fields=["status", "updated_at"])

        BookingUpdate.objects.create(
            booking=booking,
            author=user,
            note=note or f"Status changed from {old_status} to {new_status}.",
            status_changed_to=new_status,
        )

        logger.info("Booking %s status: %s → %s by %s", pk, old_status, new_status, user.phone)
        return Response(BookingSerializer(booking).data)


class BookingCancelView(APIView):
    """
    POST /api/v1/bookings/{pk}/cancel/
    Customer cancels their own pending/confirmed booking.
    """

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        user = request.user
        try:
            if user.role == Role.CUSTOMER:
                booking = Booking.objects.get(pk=pk, customer=user)
            elif user.role == Role.ADMIN:
                booking = Booking.objects.get(pk=pk)
            else:
                raise PermissionDenied
        except Booking.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        validate_transition(booking.status, BookingStatus.CANCELLED, user.role)
        booking.status = BookingStatus.CANCELLED
        booking.save(update_fields=["status", "updated_at"])

        BookingUpdate.objects.create(
            booking=booking,
            author=user,
            note="Booking cancelled.",
            status_changed_to=BookingStatus.CANCELLED,
        )
        return Response({"detail": "Booking cancelled."}, status=status.HTTP_200_OK)


class AssignCaretakerView(APIView):
    """
    POST /api/v1/bookings/{pk}/assign/  — admin only
    Body: { "caretaker_id": "<uuid>" }
    """

    permission_classes = [IsAdmin]

    def post(self, request, pk):
        try:
            booking = Booking.objects.get(pk=pk)
        except Booking.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)

        serializer = AssignCaretakerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        caretaker = serializer.validated_data["caretaker_id"]  # User object after validation

        validate_transition(booking.status, BookingStatus.ASSIGNED, Role.ADMIN)

        booking.caretaker = caretaker
        booking.status = BookingStatus.ASSIGNED
        booking.save(update_fields=["caretaker", "status", "updated_at"])

        BookingUpdate.objects.create(
            booking=booking,
            author=request.user,
            note=f"Caretaker {caretaker.phone} assigned.",
            status_changed_to=BookingStatus.ASSIGNED,
        )

        # Notify caretaker
        if caretaker.phone:
            notifier = _notifier()
            notifier.send_sms(
                caretaker.phone,
                f"ElderLink: You have been assigned booking #{str(booking.id)[:8]} "
                f"for {booking.elder.name} on {booking.scheduled_at.strftime('%d %b %Y %I:%M %p')}.",
            )

        return Response(BookingSerializer(booking).data, status=status.HTTP_200_OK)


class BookingUpdateListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/bookings/{pk}/updates/
    POST /api/v1/bookings/{pk}/updates/  — caretaker / admin add note
    """

    serializer_class = BookingUpdateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def _get_booking(self):
        user = self.request.user
        pk = self.kwargs["pk"]
        try:
            if user.role == Role.ADMIN:
                return Booking.objects.get(pk=pk)
            if user.role == Role.CUSTOMER:
                return Booking.objects.get(pk=pk, customer=user)
            if user.role == Role.CARETAKER:
                return Booking.objects.get(pk=pk, caretaker=user)
        except Booking.DoesNotExist:
            pass
        from rest_framework.exceptions import NotFound
        raise NotFound

    def get_queryset(self):
        booking = self._get_booking()
        return BookingUpdate.objects.filter(booking=booking).select_related("author")

    def perform_create(self, serializer):
        user = self.request.user
        if user.role not in (Role.CARETAKER, Role.ADMIN):
            raise PermissionDenied("Only caretakers and admins can post booking updates.")
        booking = self._get_booking()
        serializer.save(booking=booking, author=user)
