"""Tests for service catalog: admin-only writes, public reads."""
import pytest
from catalog.models import Service


def make_service(**kwargs):
    defaults = {
        "name": "Test Service",
        "category": "hospital_visit",
        "description": "A test service",
        "base_price": "500.00",
        "duration_minutes": 120,
        "is_active": True,
    }
    defaults.update(kwargs)
    return Service.objects.create(**defaults)


@pytest.mark.django_db
class TestServiceCatalog:
    LIST_URL = "/api/v1/services/"

    def detail_url(self, pk):
        return f"/api/v1/services/{pk}/"

    def test_customer_can_list_active_services(self, auth_client):
        make_service(name="Active Service")
        make_service(name="Inactive Service", is_active=False)
        resp = auth_client.get(self.LIST_URL)
        assert resp.status_code == 200
        # Inactive filtered out for non-admin
        names = [s["name"] for s in resp.data["results"]]
        assert "Active Service" in names
        assert "Inactive Service" not in names

    def test_admin_sees_inactive_services(self, admin_client):
        make_service(name="S1")
        make_service(name="S2", is_active=False)
        resp = admin_client.get(self.LIST_URL)
        names = [s["name"] for s in resp.data["results"]]
        assert "S2" in names

    def test_customer_cannot_create_service(self, auth_client):
        resp = auth_client.post(self.LIST_URL, {"name": "Hack", "base_price": "0"})
        assert resp.status_code == 403

    def test_admin_can_create_service(self, admin_client):
        data = {
            "name": "New Service",
            "category": "outing",
            "description": "Desc",
            "base_price": "399.00",
            "duration_minutes": 90,
        }
        resp = admin_client.post(self.LIST_URL, data)
        assert resp.status_code == 201

    def test_admin_can_toggle_active(self, admin_client):
        svc = make_service(name="Toggle Me")
        resp = admin_client.patch(self.detail_url(svc.pk), {"is_active": False})
        assert resp.status_code == 200
        svc.refresh_from_db()
        assert not svc.is_active
