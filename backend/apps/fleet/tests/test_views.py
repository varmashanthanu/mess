"""
Tests for fleet: vehicle types, vehicle CRUD, and admin verification.
"""

import pytest

BASE = "/api/v1/fleet"


@pytest.mark.django_db
class TestVehicleTypes:
    url = f"{BASE}/vehicle-types/"

    def test_public_endpoint_returns_vehicle_types(self, api_client, vehicle_type):
        resp = api_client.get(self.url)
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] >= 1
        assert "next" in data and "previous" in data
        names = [vt["name"] for vt in data["results"]]
        assert vehicle_type.name in names


@pytest.mark.django_db
class TestVehicleCRUD:
    url = f"{BASE}/vehicles/"

    def _payload(self, vehicle_type_id):
        return {
            "registration_number": "DK-9999-Z",
            "vehicle_type": str(vehicle_type_id),
            "make": "Renault",
            "model": "Trucks T",
            "year": 2020,
        }

    def test_driver_creates_vehicle(self, driver_client, vehicle_type):
        resp = driver_client.post(self.url, self._payload(vehicle_type.id))
        assert resp.status_code == 201
        data = resp.json()
        assert data["registration_number"] == "DK-9999-Z"

    def test_shipper_cannot_create_vehicle(self, shipper_client, shipper, vehicle_type):
        resp = shipper_client.post(self.url, self._payload(vehicle_type.id))
        # Shipper role is not allowed as owner in Vehicle model
        assert resp.status_code == 403
        from apps.fleet.models import Vehicle

        assert not Vehicle.objects.filter(owner=shipper).exists()

    def test_driver_lists_own_vehicles(self, driver_client, vehicle):
        resp = driver_client.get(self.url)
        assert resp.status_code == 200
        ids = [v["id"] for v in resp.json()["results"]]
        assert str(vehicle.id) in ids

    def test_duplicate_registration_fails(self, driver_client, vehicle, vehicle_type):
        resp = driver_client.post(
            self.url,
            {
                "registration_number": vehicle.registration_number,
                "vehicle_type": str(vehicle_type.id),
            },
        )
        assert resp.status_code == 400

    def test_update_vehicle(self, driver_client, vehicle):
        resp = driver_client.patch(f"{self.url}{vehicle.id}/", {"color": "Blue"})
        assert resp.status_code == 200
        assert resp.json()["color"] == "Blue"
        vehicle.refresh_from_db()
        assert vehicle.color == "Blue"

    def test_deactivate_vehicle(self, driver_client, vehicle):
        resp = driver_client.delete(f"{self.url}{vehicle.id}/")
        assert resp.status_code == 204
        vehicle.refresh_from_db()
        assert vehicle.is_active is False

    def test_unauthenticated_request_rejected(self, api_client, vehicle_type):
        resp = api_client.post(self.url, self._payload(vehicle_type.id))
        assert resp.status_code == 401


@pytest.mark.django_db
class TestAdminVehicleVerification:
    def test_admin_verifies_vehicle(self, admin_client, vehicle):
        vehicle.is_verified = False
        vehicle.save(update_fields=["is_verified"])
        resp = admin_client.patch(f"{BASE}/vehicles/{vehicle.id}/verify/")
        assert resp.status_code == 200
        vehicle.refresh_from_db()
        assert vehicle.is_verified

    def test_non_admin_cannot_verify(self, driver_client, vehicle):
        vehicle.is_verified = False
        vehicle.save(update_fields=["is_verified"])
        resp = driver_client.patch(f"{BASE}/vehicles/{vehicle.id}/verify/")
        assert resp.status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_other_user_cannot_access_vehicle(shipper_client, vehicle, method):
    response = getattr(shipper_client, method)(
        f"{BASE}/vehicles/{vehicle.id}/",
        {"color": "Stolen"} if method == "patch" else {},
    )
    assert response.status_code == 403
    vehicle.refresh_from_db()
    assert vehicle.is_active
    assert vehicle.color != "Stolen"


@pytest.mark.django_db
def test_carrier_can_register_vehicle(api_client, vehicle_type):
    from apps.accounts.models import User
    from apps.fleet.models import Vehicle

    carrier = User.objects.create_user(
        phone_number="+221775555555", password="testpass", role="CARRIER"
    )
    api_client.force_authenticate(carrier)
    response = api_client.post(
        f"{BASE}/vehicles/",
        {
            "registration_number": "DK-CARRIER-1",
            "vehicle_type": str(vehicle_type.id),
        },
    )
    assert response.status_code == 201
    assert Vehicle.objects.get(pk=response.json()["id"]).owner == carrier


@pytest.mark.django_db
def test_admin_can_update_vehicle(admin_client, vehicle):
    response = admin_client.patch(f"{BASE}/vehicles/{vehicle.id}/", {"color": "Green"})
    assert response.status_code == 200
    vehicle.refresh_from_db()
    assert vehicle.color == "Green"
