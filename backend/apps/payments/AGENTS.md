# Payments

Transactions and provider integrations. Models are in [models.py](models.py), REST behavior in
[views.py](views.py), and response contracts in [serializers.py](serializers.py).
Read [backend guidance](../../AGENTS.md) and the root workflow rules first.

Keep provider HTTP calls mocked in tests. Preserve webhook verification and transaction ownership. Use providers/base.py and providers/wave.py to understand the provider contract.

Existing tests: [tests/test_providers.py](tests/test_providers.py). Extend the closest test before adding a new file.
Run from the repository root:

```sh
bash scripts/test_backend.sh apps/payments/tests
```

Inside an active feature, use the approved plan and AI-DLC verification runner.
Changes to serializers also require checking the corresponding Angular model/service.
