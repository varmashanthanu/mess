# Tracking

Driver GPS updates and order tracking. Models are in [models.py](models.py), REST behavior in
[views.py](views.py), and response contracts in [serializers.py](serializers.py).
Read [backend guidance](../../AGENTS.md) and the root workflow rules first.

Check both views.py and consumers.py for role/ownership checks. Keep external map requests out of tests and preserve the tracking API shapes consumed by the frontend.

Existing tests: [tests/test_models.py](tests/test_models.py). Extend the closest test before adding a new file.
Run from the repository root:

```sh
bash scripts/test_backend.sh apps/tracking/tests
```

Inside an active feature, use the approved plan and AI-DLC verification runner.
Changes to serializers also require checking the corresponding Angular model/service.
