import uuid

from django.conf import settings
from django.db import models


class BookingStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    CONFIRMED = "confirmed", "Confirmed"
    ASSIGNED = "assigned", "Assigned"
    IN_PROGRESS = "in_progress", "In Progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


class Booking(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    elder = models.ForeignKey(
        "profiles.ElderProfile",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    service = models.ForeignKey(
        "catalog.Service",
        on_delete=models.PROTECT,
        related_name="bookings",
    )
    caretaker = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_bookings",
    )
    status = models.CharField(
        max_length=20,
        choices=BookingStatus.choices,
        default=BookingStatus.PENDING,
        db_index=True,
    )
    scheduled_at = models.DateTimeField(db_index=True)
    address = models.TextField()
    notes = models.TextField(blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, help_text="Quoted amount in INR")
    # Reminder flags
    reminder_24h_sent = models.BooleanField(default=False)
    reminder_2h_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Booking"
        verbose_name_plural = "Bookings"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Booking {self.id} — {self.service.name} for {self.elder.name} [{self.status}]"

    @property
    def amount_paise(self) -> int:
        return int(self.amount * 100)


class BookingUpdate(models.Model):
    """Caretaker / admin progress notes attached to a booking."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="updates")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    note = models.TextField()
    status_changed_to = models.CharField(
        max_length=20,
        choices=BookingStatus.choices,
        blank=True,
    )
    photo = models.ImageField(upload_to="booking_updates/", null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Booking Update"
        verbose_name_plural = "Booking Updates"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Update on {self.booking_id} by {self.author.phone}"
