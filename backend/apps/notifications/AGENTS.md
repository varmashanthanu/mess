# Notifications

In-app notifications, SMS, and background tasks. Models are in [models.py](models.py), REST behavior in
[views.py](views.py), and response contracts in [serializers.py](serializers.py).
Read [backend guidance](../../AGENTS.md) and the root workflow rules first.

Keep SMS/push calls mocked and use in-memory Channels/Celery for local tests.
Direct order acceptance replaced bidding; test notifications through the acceptance
API and notify_order_status_change. Do not restore removed bid APIs for old tests.

Existing tests: [tests/test_tasks.py](tests/test_tasks.py). Extend the closest test before adding a new file.
Run from the repository root:

```sh
bash scripts/test_backend.sh apps/notifications/tests
```

Inside an active feature, use the approved plan and AI-DLC verification runner.
Changes to serializers also require checking the corresponding Angular model/service.
