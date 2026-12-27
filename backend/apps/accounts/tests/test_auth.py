"""
Tests for accounts: registration, OTP verification, login, logout.
"""

from datetime import timedelta

import pytest

from django.utils import timezone


@pytest.mark.django_db
class TestRegistration:
    url = "/api/v1/auth/register/"

    def _payload(self, **overrides):
        return {
            "phone_number": "+221771111111",
            "first_name": "Test",
            "last_name": "User",
            "role": "SHIPPER",
            "password": "securepass1",
            "password_confirm": "securepass1",
            **overrides,
        }

    def test_shipper_registration_succeeds(self, api_client):
        resp = api_client.post(self.url, self._payload())
        assert resp.status_code == 201
        data = resp.json()
        assert "access" in data
        assert "refresh" in data
        assert data["user"]["role"] == "SHIPPER"

    def test_driver_registration_creates_driver_profile(self, api_client):
        resp = api_client.post(self.url, self._payload(role="DRIVER"))
        assert resp.status_code == 201
        from apps.accounts.models import DriverProfile, User

        user = User.objects.get(phone_number="+221771111111")
        assert DriverProfile.objects.filter(user=user).exists()

    def test_password_mismatch_fails(self, api_client):
        resp = api_client.post(self.url, self._payload(password_confirm="wrong"))
        assert resp.status_code == 400

    def test_admin_self_registration_forbidden(self, api_client):
        resp = api_client.post(self.url, self._payload(role="ADMIN"))
        assert resp.status_code == 400

    def test_duplicate_phone_fails(self, api_client, shipper):
        resp = api_client.post(
            self.url, self._payload(phone_number=str(shipper.phone_number))
        )
        assert resp.status_code == 400

    def test_short_password_fails(self, api_client):
        resp = api_client.post(
            self.url, self._payload(password="short", password_confirm="short")
        )
        assert resp.status_code == 400


@pytest.mark.django_db
class TestLogin:
    url = "/api/v1/auth/login/"

    def test_valid_credentials_return_tokens(self, api_client, shipper):
        resp = api_client.post(
            self.url,
            {
                "phone_number": str(shipper.phone_number),
                "password": "testpass123",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access" in data
        assert "refresh" in data

    def test_wrong_password_fails(self, api_client, shipper):
        resp = api_client.post(
            self.url,
            {
                "phone_number": str(shipper.phone_number),
                "password": "wrongpassword",
            },
        )
        assert resp.status_code == 401

    def test_unknown_phone_fails(self, api_client):
        resp = api_client.post(
            self.url,
            {
                "phone_number": "+221799999999",
                "password": "anything",
            },
        )
        assert resp.status_code == 401


@pytest.mark.django_db
class TestOTPVerification:
    def test_registration_verifies_user_without_sms(self, api_client):
        from apps.accounts.models import PhoneVerification, User

        response = api_client.post(
            "/api/v1/auth/register/", TestRegistration()._payload()
        )
        assert response.status_code == 201
        user = User.objects.get(phone_number="+221771111111")
        assert user.is_verified
        assert not PhoneVerification.objects.filter(user=user).exists()

    @pytest.mark.parametrize("endpoint", ["request", "verify"])
    def test_disabled_otp_routes_have_no_side_effects(
        self, shipper_client, shipper, endpoint
    ):
        from apps.accounts.models import PhoneVerification

        shipper.is_verified = False
        shipper.save(update_fields=["is_verified"])
        response = shipper_client.post(
            f"/api/v1/auth/otp/{endpoint}/",
            {
                "phone_number": str(shipper.phone_number),
                "otp": "123456",
            },
        )
        assert response.status_code == 404
        shipper.refresh_from_db()
        assert not shipper.is_verified
        assert not PhoneVerification.objects.exists()

    def _serializer(self, shipper, otp):
        from apps.accounts.serializers import VerifyOTPSerializer

        return VerifyOTPSerializer(
            data={"phone_number": str(shipper.phone_number), "otp": otp}
        )

    def test_correct_otp_selects_verification_record(self, shipper):
        from apps.accounts.models import PhoneVerification

        verification = PhoneVerification.objects.create(
            user=shipper,
            otp="123456",
            phone_number=shipper.phone_number,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        serializer = self._serializer(shipper, "123456")
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data["verification"] == verification

    def test_wrong_otp_fails(self, shipper):
        from apps.accounts.models import PhoneVerification

        PhoneVerification.objects.create(
            user=shipper,
            otp="123456",
            phone_number=shipper.phone_number,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        serializer = self._serializer(shipper, "000000")
        assert not serializer.is_valid()
        assert str(serializer.errors["otp"][0]) == "Incorrect OTP."

    def test_expired_otp_fails(self, shipper):
        from apps.accounts.models import PhoneVerification

        PhoneVerification.objects.create(
            user=shipper,
            otp="123456",
            phone_number=shipper.phone_number,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        serializer = self._serializer(shipper, "123456")
        assert not serializer.is_valid()
        assert str(serializer.errors["otp"][0]) == "Invalid or expired OTP."

    def test_used_otp_fails(self, shipper):
        from apps.accounts.models import PhoneVerification

        PhoneVerification.objects.create(
            user=shipper,
            otp="123456",
            phone_number=shipper.phone_number,
            expires_at=timezone.now() + timedelta(minutes=10),
            is_used=True,
        )
        serializer = self._serializer(shipper, "123456")
        assert not serializer.is_valid()
        assert str(serializer.errors["otp"][0]) == "Invalid or expired OTP."


@pytest.mark.django_db
class TestMeEndpoint:
    url = "/api/v1/accounts/me/"

    def test_authenticated_user_gets_profile(self, shipper_client, shipper):
        resp = shipper_client.get(self.url)
        assert resp.status_code == 200
        assert resp.json()["role"] == "SHIPPER"

    def test_unauthenticated_request_fails(self, api_client):
        resp = api_client.get(self.url)
        assert resp.status_code == 401

    def test_update_first_name(self, shipper_client, shipper):
        resp = shipper_client.patch(self.url, {"first_name": "Modou"})
        assert resp.status_code == 200
        shipper.refresh_from_db()
        assert shipper.first_name == "Modou"


@pytest.mark.django_db
class TestDriverAvailability:
    url = "/api/v1/accounts/me/availability/"

    def test_driver_can_toggle_availability(self, driver_client, driver):
        resp = driver_client.patch(self.url, {"is_available": False})
        assert resp.status_code == 200
        driver.driver_profile.refresh_from_db()
        assert driver.driver_profile.is_available is False

    def test_shipper_cannot_set_availability(self, shipper_client):
        resp = shipper_client.patch(self.url, {"is_available": True})
        assert resp.status_code == 403
