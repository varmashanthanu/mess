# Django configuration

[settings/base.py](settings/base.py) defines shared apps/services; settings overrides
live in [settings](settings). [urls.py](urls.py) routes REST APIs and
[asgi.py](asgi.py) assembles asynchronous entry points. [celery_app.py](celery_app.py)
configures background tasks.

Keep development, production, and local-test behavior separate. Never point tests
at hosted databases. [settings/test.py](settings/test.py) isolates local services;
[settings/env.py](settings/env.py) implements the application's environment loader.

From the root, run `bash scripts/test_backend.sh --check` and
`bash scripts/test_backend.sh --migrations`. Run the full backend suite for shared
settings changes. Do not add secrets or production credentials to tracked files.
