"""Tests for elder profile ownership and permission enforcement."""
import pytest

from accounts.tests.factories import UserFactory
from profiles.models import ElderProfile
from profiles.tests.factories import ElderProfileFactory


@pytest.mark.django_db
class TestElderProfilePermissions:
    LIST_URL = "/api/v1/elders/"

    def detail_url(self, pk):
        return f"/api/v1/elders/{pk}/"

    def test_unauthenticated_cannot_list(self, api_client):
        resp = api_client.get(self.LIST_URL)
        assert resp.status_code == 401

    def test_customer_sees_only_own_profiles(self, auth_client):
        owner = auth_client._user
        ElderProfileFactory(owner=owner)
        ElderProfileFactory()  # belongs to another customer
        resp = auth_client.get(self.LIST_URL)
        assert resp.status_code == 200
        assert resp.data["count"] == 1

    def test_admin_sees_all_profiles(self, admin_client):
        ElderProfileFactory()
        ElderProfileFactory()
        resp = admin_client.get(self.LIST_URL)
        assert resp.status_code == 200
        assert resp.data["count"] == 2

    def test_caretaker_sees_no_profiles(self, caretaker_client):
        ElderProfileFactory()
        resp = caretaker_client.get(self.LIST_URL)
        assert resp.status_code == 200
        assert resp.data["count"] == 0

    def test_customer_can_create_elder_profile(self, auth_client):
        data = {
            "name": "Grandma",
            "age": 72,
            "gender": "female",
            "address": "123 MG Road, Bangalore",
            "emergency_contact_name": "Son",
            "emergency_contact_phone": "+919876543000",
        }
        resp = auth_client.post(self.LIST_URL, data)
        assert resp.status_code == 201
        assert ElderProfile.objects.filter(owner=auth_client._user).count() == 1

    def test_customer_cannot_access_other_profile(self, auth_client):
        other_profile = ElderProfileFactory()  # different owner
        resp = auth_client.get(self.detail_url(other_profile.pk))
        assert resp.status_code == 404

    def test_customer_can_update_own_profile(self, auth_client):
        profile = ElderProfileFactory(owner=auth_client._user)
        resp = auth_client.patch(self.detail_url(profile.pk), {"name": "New Name"})
        assert resp.status_code == 200
        assert resp.data["name"] == "New Name"

    def test_customer_can_delete_own_profile(self, auth_client):
        profile = ElderProfileFactory(owner=auth_client._user)
        resp = auth_client.delete(self.detail_url(profile.pk))
        assert resp.status_code == 204
        assert not ElderProfile.objects.filter(pk=profile.pk).exists()
