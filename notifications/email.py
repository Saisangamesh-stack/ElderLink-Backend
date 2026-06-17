"""Email OTP delivery via Django's configured EMAIL_BACKEND (SMTP in prod, console in dev)."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger("elderlink.notifications")


def send_otp_email(email: str, otp: str) -> None:
    subject = "Your ElderLink verification code"
    message = (
        f"Your ElderLink verification code is: {otp}\n\n"
        f"This code expires in {settings.OTP_EXPIRY_MINUTES} minutes. "
        "If you didn't request this, you can ignore this email."
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )
    logger.info("Email OTP sent", extra={"email": email})


def send_booking_confirmation_email(booking) -> None:
    """Email the customer once their booking is paid & confirmed. No-op if they have no email on file."""
    email = booking.customer.email
    if not email:
        return

    when = timezone.localtime(booking.scheduled_at).strftime("%d %b %Y, %I:%M %p")
    subject = f"Booking confirmed: {booking.service.name} on {when}"
    message = (
        f"Hi {booking.customer.name or 'there'},\n\n"
        f"Your booking is confirmed!\n\n"
        f"Service: {booking.service.name}\n"
        f"For: {booking.elder.name}\n"
        f"When: {when}\n"
        f"Address: {booking.address}\n"
        f"Amount paid: ₹{booking.amount}\n"
        f"Booking ID: {str(booking.id)[:8].upper()}\n\n"
        "We'll send a reminder before your appointment. "
        "You can track updates anytime from the ElderLink app.\n\n"
        "Thank you for choosing ElderLink."
    )
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )
    logger.info("Booking confirmation email sent", extra={"email": email, "booking_id": str(booking.id)})
