from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class OTPRequestThrottle(AnonRateThrottle):
    """3 OTP requests per 10 minutes per IP (covers the unauthenticated phase)."""

    scope = "otp_request"


class EmailOTPRequestThrottle(AnonRateThrottle):
    """Separate per-IP bucket for email OTP requests, independent of phone OTP."""

    scope = "otp_email_request"


class AuthWriteThrottle(UserRateThrottle):
    scope = "auth_write"
