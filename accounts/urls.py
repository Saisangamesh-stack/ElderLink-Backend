"""OTP auth endpoints: /api/v1/otp/"""
from django.urls import path

from .views import EmailOTPRequestView, EmailOTPVerifyView, OTPRequestView, OTPVerifyView

urlpatterns = [
    path("request/", OTPRequestView.as_view(), name="otp-request"),
    path("verify/", OTPVerifyView.as_view(), name="otp-verify"),
    path("email/request/", EmailOTPRequestView.as_view(), name="otp-email-request"),
    path("email/verify/", EmailOTPVerifyView.as_view(), name="otp-email-verify"),
]
