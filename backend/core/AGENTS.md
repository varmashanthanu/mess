# Shared backend code

[permissions.py](permissions.py) defines role/object access rules;
[pricing.py](pricing.py) contains price calculations. Response handling lives in
[exceptions.py](exceptions.py) and [pagination.py](pagination.py).

Extend [tests/test_pricing.py](tests/test_pricing.py) for pricing behavior. From the
repository root run `bash scripts/test_backend.sh core/tests`. Permission changes
also need affected API tests; see [orders](../apps/orders/tests/test_views.py) and
[fleet](../apps/fleet/tests/test_views.py). Use literal expected amounts and explicit
role/ownership cases. Preserve public response shapes across frontend consumers.
