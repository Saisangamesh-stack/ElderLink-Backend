"""Tests for email OTP auth flow, rate limiting, and JWT issuance."""
from datetime import timedelta

import pytest
from django.core import mail
from django.utils import timezone

from accounts.models import OTPRequest, User
from accounts.services import _hash_otp


@pytest.mark.django_db
class TestEmailOTPRequest:
    URL = "/api/v1/otp/email/request/"

    def test_valid_email_returns_200(self, api_client):
        resp = api_client.post(self.URL, {"email": "alice@example.com"})
        assert resp.status_code == 200
        assert "OTP sent" in resp.data["detail"]

    def test_otp_record_created(self, api_client):
        api_client.post(self.URL, {"email": "alice@example.com"})
        assert OTPRequest.objects.filter(email="alice@example.com").exists()

    def test_otp_email_sent(self, api_client):
        api_client.post(self.URL, {"email": "alice@example.com"})
        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == ["alice@example.com"]

    def test_invalid_email_returns_400(self, api_client):
        resp = api_client.post(self.URL, {"email": "not-an-email"})
        assert resp.status_code == 400

    def test_rate_limit_exceeded(self, api_client, settings):
        settings.OTP_MAX_REQUESTS = 2
        settings.OTP_RATE_WINDOW_MINUTES = 10
        email = "bob@example.com"
        api_client.post(self.URL, {"email": email})
        api_client.post(self.URL, {"email": email})
        resp = api_client.post(self.URL, {"email": email})
        assert resp.status_code == 429


@pytest.mark.django_db
class TestEmailOTPVerify:
    REQUEST_URL = "/api/v1/otp/email/request/"
    VERIFY_URL = "/api/v1/otp/email/verify/"

    def _get_otp(self, email):
        """Return the plain OTP for a given email by inspecting the DB hash."""
        otp = "123456"
        OTPRequest.objects.filter(email=email).delete()
        OTPRequest.objects.create(
            email=email,
            hashed_otp=_hash_otp(otp),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        return otp

    def test_valid_otp_returns_tokens(self, api_client):
        email = "carol@example.com"
        otp = self._get_otp(email)
        resp = api_client.post(self.VERIFY_URL, {"email": email, "otp": otp})
        assert resp.status_code == 200
        assert "access" in resp.data
        assert "refresh" in resp.data
        assert resp.data["user"]["email"] == email

    def test_first_login_creates_user(self, api_client):
        email = "dave@example.com"
        otp = self._get_otp(email)
        api_client.post(self.VERIFY_URL, {"email": email, "otp": otp})
        assert User.objects.filter(email=email).exists()

    def test_second_login_does_not_duplicate(self, api_client):
        email = "erin@example.com"
        otp = self._get_otp(email)
        api_client.post(self.VERIFY_URL, {"email": email, "otp": otp})
        otp2 = self._get_otp(email)
        api_client.post(self.VERIFY_URL, {"email": email, "otp": otp2})
        assert User.objects.filter(email=email).count() == 1

    def test_wrong_otp_returns_400(self, api_client):
        email = "frank@example.com"
        self._get_otp(email)
        resp = api_client.post(self.VERIFY_URL, {"email": email, "otp": "000000"})
        assert resp.status_code == 400

    def test_expired_otp_returns_400(self, api_client):
        email = "grace@example.com"
        OTPRequest.objects.create(
            email=email,
            hashed_otp=_hash_otp("654321"),
            expires_at=timezone.now() - timedelta(minutes=1),  # already expired
        )
        resp = api_client.post(self.VERIFY_URL, {"email": email, "otp": "654321"})
        assert resp.status_code == 400

    def test_used_otp_cannot_be_reused(self, api_client):
        email = "henry@example.com"
        otp = self._get_otp(email)
        api_client.post(self.VERIFY_URL, {"email": email, "otp": otp})
        # OTP is now used; second attempt should fail
        resp = api_client.post(self.VERIFY_URL, {"email": email, "otp": otp})
        assert resp.status_code == 400
