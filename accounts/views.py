import logging

from django.conf import settings
from django.utils.module_loading import import_string
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from notifications.email import send_otp_email

from .models import User
from .serializers import (
    EmailOTPRequestSerializer,
    EmailOTPVerifySerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    UserMeSerializer,
)
from .services import (
    OTPInvalidOrExpired,
    OTPRateLimitExceeded,
    request_email_otp,
    request_otp,
    verify_email_otp,
    verify_otp,
)
from .throttles import AuthWriteThrottle, EmailOTPRequestThrottle, OTPRequestThrottle

logger = logging.getLogger("elderlink.accounts")


def _get_notifier():
    backend_cls = import_string(settings.NOTIFIER_BACKEND)
    return backend_cls()


class OTPRequestView(APIView):
    """
    POST /api/v1/otp/request/
    Generate and send a 6-digit OTP to the provided phone number.
    Rate-limited to 3 requests per 10 minutes per phone/IP.
    """

    permission_classes = [AllowAny]
    throttle_classes = [OTPRequestThrottle]

    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone"]

        try:
            otp = request_otp(phone)
        except OTPRateLimitExceeded as e:
            return Response({"detail": str(e)}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        notifier = _get_notifier()
        notifier.send_otp(phone, otp)

        return Response(
            {"detail": "OTP sent successfully."},
            status=status.HTTP_200_OK,
        )


class OTPVerifyView(APIView):
    """
    POST /api/v1/otp/verify/
    Validate OTP → create user on first login → return JWT pair.
    """

    permission_classes = [AllowAny]
    throttle_classes = [AuthWriteThrottle]

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone"]
        otp = serializer.validated_data["otp"]

        try:
            verify_otp(phone, otp)
        except OTPInvalidOrExpired as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        user, created = User.objects.get_or_create(
            phone=phone,
            defaults={"role": "customer"},
        )

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": {
                    "id": str(user.id),
                    "phone": user.phone,
                    "name": user.name,
                    "role": user.role,
                },
                "created": created,
            },
            status=status.HTTP_200_OK,
        )


class EmailOTPRequestView(APIView):
    """
    POST /api/v1/otp/email/request/
    Generate and send a 6-digit OTP to the provided email address.
    Rate-limited to 3 requests per 10 minutes per email/IP.
    """

    permission_classes = [AllowAny]
    throttle_classes = [EmailOTPRequestThrottle]

    def post(self, request):
        serializer = EmailOTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        try:
            otp = request_email_otp(email)
        except OTPRateLimitExceeded as e:
            return Response({"detail": str(e)}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        send_otp_email(email, otp)

        return Response(
            {"detail": "OTP sent successfully."},
            status=status.HTTP_200_OK,
        )


class EmailOTPVerifyView(APIView):
    """
    POST /api/v1/otp/email/verify/
    Validate email OTP → create user on first login → return JWT pair.
    """

    permission_classes = [AllowAny]
    throttle_classes = [AuthWriteThrottle]

    def post(self, request):
        serializer = EmailOTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        otp = serializer.validated_data["otp"]

        try:
            verify_email_otp(email, otp)
        except OTPInvalidOrExpired as e:
            return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

        user, created = User.objects.get_or_create(
            email=email,
            defaults={"role": "customer"},
        )

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": {
                    "id": str(user.id),
                    "phone": user.phone,
                    "email": user.email,
                    "name": user.name,
                    "role": user.role,
                },
                "created": created,
            },
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    """
    GET  /api/v1/users/me/   — return authenticated user profile
    PATCH /api/v1/users/me/  — update name
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserMeSerializer(request.user)
        return Response(serializer.data)

    def patch(self, request):
        serializer = UserMeSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
