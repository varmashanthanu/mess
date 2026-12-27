"""Public permission-hook contracts shared by profile and fleet endpoints."""

from types import SimpleNamespace

import pytest

from django.contrib.auth.models import AnonymousUser

from core.permissions import IsDriver, IsShipper, IsVerified


@pytest.mark.parametrize(
    "permission,role,allowed",
    [
        (IsDriver, "DRIVER", True),
        (IsDriver, "SHIPPER", False),
        (IsDriver, "ADMIN", False),
        (IsShipper, "SHIPPER", True),
        (IsShipper, "DRIVER", False),
        (IsShipper, "ADMIN", False),
    ],
)
def test_role_permissions_match_the_required_role(permission, role, allowed):
    request = SimpleNamespace(user=SimpleNamespace(is_authenticated=True, role=role))
    assert permission().has_permission(request, None) is allowed


@pytest.mark.parametrize("permission", [IsDriver, IsShipper, IsVerified])
def test_permission_rejects_anonymous_users(permission):
    request = SimpleNamespace(user=AnonymousUser())
    assert permission().has_permission(request, None) is False


@pytest.mark.parametrize("verified", [True, False])
def test_verification_permission_requires_verified_account(verified):
    request = SimpleNamespace(
        user=SimpleNamespace(is_authenticated=True, is_verified=verified)
    )
    assert IsVerified().has_permission(request, None) is verified
