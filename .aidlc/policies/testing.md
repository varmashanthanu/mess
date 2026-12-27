# Testing policy

- Prove every acceptance criterion with a test that fails when its behavior breaks.
  Changed source lines need at least 90% coverage; coverage alone is not proof.
- Read existing tests first. Prefer changing a legitimately changed expectation,
  then adding a case to an existing file, then a justified new test file.
  Reuse fixtures and helpers. Preserve existing Django/DRF test classes; prefer
  flat pytest functions and plain assertions for new tests where appropriate.
- Cover new error, empty, permission, and boundary branches and public API contracts.
- Use public seams: DRF APIClient endpoints, service functions, and components
  exercised through visible behavior. Do not mock the unit being tested.
- Do not retest framework behavior, duplicate covered cases, or test wiring just
  to raise coverage. Expected values come from literals, worked examples, or ACs.
- Keep tests deterministic: control time and randomness, stub external network
  services, and use local PostgreSQL only. Never connect tests to hosted databases.
- Backend entry point: `bash scripts/test_backend.sh` from the repository root.
  Add backend-relative pytest paths to target tests. It loads `.env.test` itself
  if present (or the human-configured ENV_FILE), without displaying credentials.
  Use POSTGRES_HOST/PORT/DB/USER/PASSWORD; the host must be loopback and the
  database name must start with mess_aidlc. Test settings isolate Redis/Celery/storage.
- Frontend: from `frontend/`, run `npm test -- --watch=false --browsers=ChromeHeadless
  --code-coverage`. Node must match `.nvmrc`; Chrome must be installed.
- Do not delete, skip, or weaken a failing test to obtain a pass. Changed ACs,
  files, approaches, or weaker tests require a recorded plan amendment and approval.
- Targeted verification selects nearby backend tests and sibling Angular specs.
  When none can be found, it falls back to the full area suite. Delivery requires
  a passing full run on the current fingerprint; ask the human before that run.
- Known failures require an exact JUnit test id, reason, and expiration date in
  config. Infrastructure errors, collection errors, and expired allowances fail.
- Formatting is scoped to edited/planned files. Existing whole-repo formatting
  debt is not a reason to silently reformat unrelated files or weaken checks.
