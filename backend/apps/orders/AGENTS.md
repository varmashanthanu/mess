# Orders

Freight lifecycle, acceptance, and delivery proof. Models are in [models.py](models.py), REST behavior in
[views.py](views.py), and response contracts in [serializers.py](serializers.py).
Read [backend guidance](../../AGENTS.md) and the root workflow rules first.

Preserve state-transition validation, shipper/driver access checks, and assignment consistency. Read both tests/test_views.py and tests/test_state_machine.py before changing lifecycle behavior.

Existing tests: [tests/test_views.py](tests/test_views.py). Extend the closest test before adding a new file.
Run from the repository root:

```sh
bash scripts/test_backend.sh apps/orders/tests
```

Inside an active feature, use the approved plan and AI-DLC verification runner.
Changes to serializers also require checking the corresponding Angular model/service.
