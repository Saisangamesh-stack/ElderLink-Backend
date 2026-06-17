"""
Celery tasks for booking reminders and medicine refill notifications.
"""
import logging
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.utils import timezone
from django.utils.module_loading import import_string

from catalog.models import ServiceCategory

logger = logging.getLogger("elderlink.bookings.tasks")


def _notifier():
    backend_cls = import_string(settings.NOTIFIER_BACKEND)
    return backend_cls()


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_otp_sms(self, phone: str, otp: str):
    """Async OTP delivery — fire-and-forget from the OTP request endpoint."""
    try:
        notifier = _notifier()
        notifier.send_otp(phone, otp)
    except Exception as exc:
        logger.error("OTP send failed for %s: %s", phone, exc)
        raise self.retry(exc=exc)


@shared_task
def check_and_send_reminders():
    """
    Runs every hour (see celery.py beat schedule).
    Sends 24h and 2h reminders for upcoming bookings.
    """
    from bookings.models import Booking, BookingStatus

    now = timezone.now()
    notifier = _notifier()

    # 24-hour window: now+23h30m → now+24h30m
    w24_start = now + timedelta(hours=23, minutes=30)
    w24_end = now + timedelta(hours=24, minutes=30)

    bookings_24h = Booking.objects.filter(
        status__in=[BookingStatus.CONFIRMED, BookingStatus.ASSIGNED],
        scheduled_at__gte=w24_start,
        scheduled_at__lte=w24_end,
        reminder_24h_sent=False,
    ).select_related("customer", "caretaker", "elder", "service")

    for booking in bookings_24h:
        msg = (
            f"ElderLink Reminder: {booking.service.name} for {booking.elder.name} "
            f"is scheduled at {booking.scheduled_at.strftime('%d %b %Y %I:%M %p')}. "
            f"Booking ID: {str(booking.id)[:8]}."
        )
        if booking.customer.phone:
            notifier.send_sms(booking.customer.phone, msg)
        if booking.caretaker and booking.caretaker.phone:
            notifier.send_sms(booking.caretaker.phone, msg)

        booking.reminder_24h_sent = True
        booking.save(update_fields=["reminder_24h_sent"])
        logger.info("24h reminder sent for booking %s", booking.id)

    # 2-hour window: now+1h30m → now+2h30m
    w2_start = now + timedelta(hours=1, minutes=30)
    w2_end = now + timedelta(hours=2, minutes=30)

    bookings_2h = Booking.objects.filter(
        status__in=[BookingStatus.CONFIRMED, BookingStatus.ASSIGNED, BookingStatus.IN_PROGRESS],
        scheduled_at__gte=w2_start,
        scheduled_at__lte=w2_end,
        reminder_2h_sent=False,
    ).select_related("customer", "caretaker", "elder", "service")

    for booking in bookings_2h:
        msg = (
            f"ElderLink: {booking.service.name} starts in ~2 hours "
            f"({booking.scheduled_at.strftime('%I:%M %p')}). "
            f"Caretaker: {booking.caretaker.phone if booking.caretaker else 'TBD'}."
        )
        if booking.customer.phone:
            notifier.send_sms(booking.customer.phone, msg)
        if booking.caretaker and booking.caretaker.phone:
            notifier.send_sms(booking.caretaker.phone, msg)

        booking.reminder_2h_sent = True
        booking.save(update_fields=["reminder_2h_sent"])
        logger.info("2h reminder sent for booking %s", booking.id)


@shared_task
def send_medicine_refill_reminders():
    """
    Runs daily at 09:00 IST (see celery.py beat schedule).
    Finds active medicine-management bookings and sends a refill reminder
    if it has been 21 days since the booking was confirmed (7-day reminder
    before the typical 28-day supply runs out).
    """
    from bookings.models import Booking, BookingStatus

    now = timezone.now()
    notifier = _notifier()

    # Active medicine-management bookings confirmed between 20.5 and 21.5 days ago
    day21_start = now - timedelta(days=21, hours=12)
    day21_end = now - timedelta(days=20, hours=12)

    bookings = Booking.objects.filter(
        service__category=ServiceCategory.MEDICINE_MANAGEMENT,
        status__in=[BookingStatus.CONFIRMED, BookingStatus.ASSIGNED, BookingStatus.IN_PROGRESS],
        created_at__gte=day21_start,
        created_at__lte=day21_end,
    ).select_related("customer", "elder", "service")

    for booking in bookings:
        msg = (
            f"ElderLink Medicine Reminder: {booking.elder.name}'s medicines may be running low. "
            f"Please arrange a refill soon (Booking {str(booking.id)[:8]})."
        )
        if booking.customer.phone:
            notifier.send_sms(booking.customer.phone, msg)
        logger.info("Medicine refill reminder sent for booking %s", booking.id)
