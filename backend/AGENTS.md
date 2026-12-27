# Backend

Django/DRF API with PostgreSQL, Celery, and Channels. Dependency pins live in
[requirements](requirements), configuration in [config/settings](config/settings),
and shared behavior in [core](core). Apps live under [apps](apps); read each app's guide.

Use Python 3.12 and `backend/.venv`. From the repository root:
`bash scripts/test_backend.sh` runs the full local suite; append `apps/orders/tests`
or `core/tests` for targeted tests. See [local setup](../docs/aidlc.md).
The runner requires loopback PostgreSQL and a dedicated database named `mess_aidlc*`.
It loads environment values without printing them. Never inspect secret files.

Use Black, isort (setup.cfg), and flake8 on changed Python files. Preserve the
existing shared fixtures in [conftest.py](conftest.py). Examples of API seams and
service seams are [order API tests](apps/orders/tests/test_views.py) and
[pricing tests](core/tests/test_pricing.py).

Preserve permissions, queryset ownership/workspace scoping, transaction boundaries,
and frontend response contracts. Test denied access as well as successful requests.
Mock external payment, SMS, map, and push integrations. Do not weaken failing tests.
