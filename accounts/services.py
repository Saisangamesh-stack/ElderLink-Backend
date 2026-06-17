"""OTP business logic: generate, hash, rate-limit, verify."""
import hashlib
import hmac
import logging
import random
import string
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import OTPRequest

logger = logging.getLogger("elderlink.accounts")


def _hash_otp(otp: str) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        otp.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()  # hmac.new is the correct call (stdlib alias for hmac.HMAC)


def _verify_otp_hash(otp: str, hashed: str) -> bool:
    return hmac.compare_digest(_hash_otp(otp), hashed)


def _generate_otp() -> str:
    return "".join(random.choices(string.digits, k=6))


class OTPRateLimitExceeded(Exception):
    pass


class OTPInvalidOrExpired(Exception):
    pass


def request_otp(phone: str) -> str:
    """
    Rate-check → generate → hash → store → return plain OTP for sending.
    Raises OTPRateLimitExceeded if the phone has hit the cap.
    """
    window_start = timezone.now() - timedelta(minutes=settings.OTP_RATE_WINDOW_MINUTES)
    recent_count = OTPRequest.objects.filter(
        phone=phone,
        created_at__gte=window_start,
    ).count()

    if recent_count >= settings.OTP_MAX_REQUESTS:
        raise OTPRateLimitExceeded(
            f"Max {settings.OTP_MAX_REQUESTS} OTP requests per "
            f"{settings.OTP_RATE_WINDOW_MINUTES} minutes exceeded."
        )

    otp = _generate_otp()
    expires_at = timezone.now() + timedelta(minutes=settings.OTP_EXPIRY_MINUTES)

    OTPRequest.objects.create(
        phone=phone,
        hashed_otp=_hash_otp(otp),
        expires_at=expires_at,
    )

    logger.info("OTP requested", extra={"phone": phone})
    return otp


def verify_otp(phone: str, otp: str) -> bool:
    """
    Validate OTP.  Marks the record used on success.
    Raises OTPInvalidOrExpired if no valid record found.
    """
    record = (
        OTPRequest.objects.filter(phone=phone, is_used=False)
        .order_by("-created_at")
        .first()
    )

    if record is None or record.is_expired:
        raise OTPInvalidOrExpired("OTP is invalid or has expired.")

    if not _verify_otp_hash(otp, record.hashed_otp):
        raise OTPInvalidOrExpired("OTP is incorrect.")

    record.is_used = True
    record.save(update_fields=["is_used"])
    logger.info("OTP verified", extra={"phone": phone})
    return True


def request_email_otp(email: str) -> str:
    """
    Rate-check → generate → hash → store → return plain OTP for emailing.
    Raises OTPRateLimitExceeded if the email has hit the cap.
    """
    window_start = timezone.now() - timedelta(minutes=settings.OTP_RATE_WINDOW_MINUTES)
    recent_count = OTPRequest.objects.filter(
        email=email,
        created_at__gte=window_start,
    ).count()

    if recent_count >= settings.OTP_MAX_REQUESTS:
        raise OTPRateLimitExceeded(
            f"Max {settings.OTP_MAX_REQUESTS} OTP requests per "
            f"{settings.OTP_RATE_WINDOW_MINUTES} minutes exceeded."
        )

    otp = _generate_otp()
    expires_at = timezone.now() + timedelta(minutes=settings.OTP_EXPIRY_MINUTES)

    OTPRequest.objects.create(
        email=email,
        hashed_otp=_hash_otp(otp),
        expires_at=expires_at,
    )

    logger.info("Email OTP requested", extra={"email": email})
    return otp


def verify_email_otp(email: str, otp: str) -> bool:
    """
    Validate an email OTP.  Marks the record used on success.
    Raises OTPInvalidOrExpired if no valid record found.
    """
    record = (
        OTPRequest.objects.filter(email=email, is_used=False)
        .order_by("-created_at")
        .first()
    )

    if record is None or record.is_expired:
        raise OTPInvalidOrExpired("OTP is invalid or has expired.")

    if not _verify_otp_hash(otp, record.hashed_otp):
        raise OTPInvalidOrExpired("OTP is incorrect.")

    record.is_used = True
    record.save(update_fields=["is_used"])
    logger.info("Email OTP verified", extra={"email": email})
    return True
