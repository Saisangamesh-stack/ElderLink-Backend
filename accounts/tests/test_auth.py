"""Tests for OTP auth flow, rate limiting, and JWT issuance."""
import pytest
from django.urls import reverse
from django.utils import timezone

from accounts.models import OTPRequest, User
from accounts.services import OTPRateLimitExceeded, request_otp


@pytest.mark.django_db
class TestOTPRequest:
    URL = "/api/v1/otp/request/"

    def test_valid_phone_returns_200(self, api_client):
        resp = api_client.post(self.URL, {"phone": "+919876543210"})
        assert resp.status_code == 200
        assert "OTP sent" in resp.data["detail"]

    def test_otp_record_created(self, api_client):
        api_client.post(self.URL, {"phone": "+919876543210"})
        assert OTPRequest.objects.filter(phone="+919876543210").exists()

    def test_invalid_phone_returns_400(self, api_client):
        resp = api_client.post(self.URL, {"phone": "abc"})
        assert resp.status_code == 400

    def test_rate_limit_exceeded(self, api_client, settings):
        settings.OTP_MAX_REQUESTS = 2
        settings.OTP_RATE_WINDOW_MINUTES = 10
        phone = "+919876543211"
        api_client.post(self.URL, {"phone": phone})
        api_client.post(self.URL, {"phone": phone})
        resp = api_client.post(self.URL, {"phone": phone})
        assert resp.status_code == 429


@pytest.mark.django_db
class TestOTPVerify:
    REQUEST_URL = "/api/v1/otp/request/"
    VERIFY_URL = "/api/v1/otp/verify/"

    def _get_otp(self, phone):
        """Return the plain OTP for a given phone by inspecting the DB hash."""
        from accounts.services import _generate_otp, _hash_otp

        otp = "123456"
        OTPRequest.objects.filter(phone=phone).delete()
        from datetime import timedelta

        OTPRequest.objects.create(
            phone=phone,
            hashed_otp=_hash_otp(otp),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        return otp

    def test_valid_otp_returns_tokens(self, api_client):
        phone = "+919876543212"
        otp = self._get_otp(phone)
        resp = api_client.post(self.VERIFY_URL, {"phone": phone, "otp": otp})
        assert resp.status_code == 200
        assert "access" in resp.data
        assert "refresh" in resp.data

    def test_first_login_creates_user(self, api_client):
        phone = "+919876543213"
        otp = self._get_otp(phone)
        api_client.post(self.VERIFY_URL, {"phone": phone, "otp": otp})
        assert User.objects.filter(phone=phone).exists()

    def test_second_login_does_not_duplicate(self, api_client):
        phone = "+919876543214"
        otp = self._get_otp(phone)
        api_client.post(self.VERIFY_URL, {"phone": phone, "otp": otp})
        otp2 = self._get_otp(phone)
        api_client.post(self.VERIFY_URL, {"phone": phone, "otp": otp2})
        assert User.objects.filter(phone=phone).count() == 1

    def test_wrong_otp_returns_400(self, api_client):
        phone = "+919876543215"
        self._get_otp(phone)
        resp = api_client.post(self.VERIFY_URL, {"phone": phone, "otp": "000000"})
        assert resp.status_code == 400

    def test_expired_otp_returns_400(self, api_client):
        from datetime import timedelta

        from accounts.services import _hash_otp

        phone = "+919876543216"
        OTPRequest.objects.create(
            phone=phone,
            hashed_otp=_hash_otp("654321"),
            expires_at=timezone.now() - timedelta(minutes=1),  # already expired
        )
        resp = api_client.post(self.VERIFY_URL, {"phone": phone, "otp": "654321"})
        assert resp.status_code == 400

    def test_used_otp_cannot_be_reused(self, api_client):
        phone = "+919876543217"
        otp = self._get_otp(phone)
        api_client.post(self.VERIFY_URL, {"phone": phone, "otp": otp})
        # OTP is now used; second attempt should fail
        resp = api_client.post(self.VERIFY_URL, {"phone": phone, "otp": otp})
        assert resp.status_code == 400


@pytest.mark.django_db
class TestMeEndpoint:
    URL = "/api/v1/users/me/"

    def test_unauthenticated_returns_401(self, api_client):
        resp = api_client.get(self.URL)
        assert resp.status_code == 401

    def test_authenticated_returns_user(self, auth_client):
        resp = auth_client.get(self.URL)
        assert resp.status_code == 200
        assert resp.data["phone"] == auth_client._user.phone

    def test_patch_name(self, auth_client):
        resp = auth_client.patch(self.URL, {"name": "Updated Name"})
        assert resp.status_code == 200
        assert resp.data["name"] == "Updated Name"

    def test_patch_role_ignored(self, auth_client):
        original_role = auth_client._user.role
        auth_client.patch(self.URL, {"role": "admin"})
        auth_client._user.refresh_from_db()
        assert auth_client._user.role == original_role
