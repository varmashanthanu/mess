# Accounts

Phone authentication, profiles, and workspace access. Models are in [models.py](models.py), REST behavior in
[views.py](views.py), and response contracts in [serializers.py](serializers.py).
Read [backend guidance](../../AGENTS.md) and the root workflow rules first.

Keep self-service profile writes scoped to the authenticated user. Review `workspace_views.py` and `views_superadmin.py` separately from ordinary profile endpoints.

Existing tests: [tests/test_auth.py](tests/test_auth.py). Extend the closest test before adding a new file.
Run from the repository root:

```sh
bash scripts/test_backend.sh apps/accounts/tests
```

Inside an active feature, use the approved plan and AI-DLC verification runner.
Changes to serializers also require checking the corresponding Angular model/service.
