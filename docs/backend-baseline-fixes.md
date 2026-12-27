# Backend baseline repairs

The complete backend suite now passes: **143 passed, zero failures or skips**.
The two changed production files have **100% changed-line coverage** (14 measured
executable lines), exceeding the unchanged 90% requirement. This is changed-line
coverage, not overall application coverage.

## Production fixes

- Fleet creation now enforces the model's driver/carrier owner restriction.
  Shippers receive HTTP 403 and no vehicle is created.
- The shared object permission recognizes `Vehicle.owner`, allowing vehicle owners
  to view, update, and deactivate their vehicles. Existing profile ownership and
  administrator behavior remain covered by the complete suite and regressions.
- Added API regressions for unrelated users attempting reads/updates/deletes,
  carrier registration, and administrator updates. Tests verify persisted state,
  not only response codes.

## Corrected obsolete tests

- Bidding was removed from the application. Notification tests now exercise the
  actual direct-acceptance API and require the exact assignment notification,
  reference, and order ID. Missing-order handling remains tested.
- SMS verification routes were deliberately disabled in commit `178d3cb`. Tests
  preserve this decision: registration verifies without SMS, disabled routes have
  no side effects, and the existing OTP serializer accepts valid codes and rejects
  incorrect, expired, and used codes. No disabled production endpoint was restored.
- Geographic tests now use explicit great-circle reference distances for the
  supplied coordinates, with tighter numeric bounds, rather than road-distance
  estimates. The road-factor assertion uses Decimal on both sides with its original
  relative tolerance.
- Fleet list tests assert the existing pagination contract. Soft-deletion tests
  require HTTP 204 and verify that the vehicle remains stored but inactive.
  The update test now requires the returned and persisted color to change instead
  of its former conditional assertion that could pass without a color field.
- Added direct public-hook tests for shared driver/shipper/verified permissions,
  including anonymous and wrong-role rejection, to guard against regressions.

No tests were skipped; no known-failure exemptions or lower thresholds were added.
Formatting was limited to touched Python files. Existing unrelated formatting debt
was left alone.

## Validation

Used Python 3.12 and a disposable PostgreSQL instance on loopback port 55439,
with role/database `mess_aidlc`. It was stopped after checks completed.

```sh
POSTGRES_PORT=55439 POSTGRES_USER=mess_aidlc bash scripts/test_backend.sh --check
POSTGRES_PORT=55439 POSTGRES_USER=mess_aidlc bash scripts/test_backend.sh --migrations
POSTGRES_PORT=55439 POSTGRES_USER=mess_aidlc bash scripts/test_backend.sh -q
```

Django reported no issues and no migration drift. The final suite took 4.03 seconds
and reported 61 warnings about the existing missing staticfiles directory. All eight
new/modified backend Python files in this checkout pass flake8, Black, and isort.
`git diff --check` passes.

The existing AI-DLC coverage function normalized the real backend report and ran
diff-cover against HEAD, covering the uncommitted backend source changes. Logs and
coverage details are in ignored `.aidlc/work/backend-fixes/`; XML/JUnit reports are
under `.aidlc/work/reports/`.

The full backend verification checks pass, but this is not a fabricated
`verify.py --full` feature approval: no feature is active, and the installation is
still uncommitted. A future gated feature must have its own approved scope, current
verification/review evidence, and human delivery approval. Commit and publication
flags remain disabled. Nothing was committed or pushed in MESS, and no file in
Ruff Day Services was edited.
