# AI-DLC installation validation

Implemented in the MESS checkout at base commit
`f4b5f40b750ed2ab3393944b3d5111cc31809967`, on `master`.
All installation changes are uncommitted; nothing was pushed or published.
No active feature or live approval was created. Both commit and delivery flags
are disabled. Disposable test repositories exercise approvals and publication
with fixture data and mocked GitHub operations.

## Backend follow-up

The initial backend failures recorded below have now been resolved. The current
full suite passes **143 tests**, with **100% changed-line source coverage** for
the repair. Django checks, migration checks, and changed-file flake8/Black/isort
also pass. See [repair details](backend-baseline-fixes.md). The original installation
results below are retained as history, not the current backend status.

## Implemented

- Shared intent/plan/execute/delivery engine, templates, policies, verification,
  independent review runner, PR rendering, and checked delivery operations.
- Codex `$aidlc` and Claude `/aidlc` entry points with separate hook registrations.
- CLI identifier normalization, Claude read/edit/write support, and protected
  Claude configuration. Missing identifiers fail closed.
- Python 3.12 compatibility correction in the copied verifier.
- MESS-specific backend/frontend lanes, explicit coverage paths, and local-only
  PostgreSQL test settings/runner.
- Black/isort/flake8 integration and scoped Prettier formatting. Corrected the
  existing isort `FIRST_PARTY` section spelling to `FIRSTPARTY`; no broad reformat.
- A routed-page test replacing obsolete Angular starter assertions, plus setup
  instructions and fifteen root/area context documents.

## Initial installation results

| Check | Result |
| --- | --- |
| `backend/.venv/bin/python -m pytest .aidlc/tests -q` | **190 passed**, 23.09 seconds |
| Both skill validators | Passed |
| Django `--check` through trusted runner | Passed, no issues |
| Django migration drift through trusted runner | Passed, no changes detected |
| Backend full suite through trusted runner | Blocked during collection by existing missing notification task import |
| Backend `core/tests` through trusted runner | 15 passed, 3 failed; XML/JUnit written |
| Angular `npm run test:ci` | Passed, one Chrome Headless test; LCOV written |
| TypeScript app and spec configurations | Both passed |
| Angular `npm run build` | Passed; existing style-budget/CommonJS warnings |
| Cobertura / LCOV path normalization | Passed against real reports: 149 / 2 source paths |
| New test settings flake8/isort; framework Black | Passed |
| Existing backend formatter/lint baseline | Not clean; details below |
| Context document links | Fifteen guides checked, zero missing targets |
| `git diff --check` | Passed |
| Ruff Day reference hashes | All 24 copied reference source files unchanged |
| Gate status | `active: null` |

Application tests used a disposable loopback PostgreSQL 15 instance on port 55439,
role/database `mess_aidlc`. It was stopped after validation. This does not alter or
validate the production PostgreSQL 16 deployment. Python dependencies installed
successfully and `pip check` found no conflicts. Node 22.22.0 and Chrome Headless
159 were used for frontend checks.

The restricted initial frontend build aborted and Karma could not bind its local
port. Reruns with normal local process permissions completed successfully; the
results above refer to those completed runs.

## Initial backend failures (resolved)

Full command:

```sh
POSTGRES_PORT=55439 POSTGRES_USER=mess_aidlc bash scripts/test_backend.sh -q
```

Collection fails in `backend/apps/notifications/tests/test_tasks.py`: it imports
`notify_bid_accepted` from `apps.notifications.tasks`, where that name is absent.
No application tests run after this collection failure.

The separate targeted command `bash scripts/test_backend.sh core/tests -q`, with
the same local DB variables, runs eighteen tests. These three fail with float versus
Decimal arithmetic inside `pytest.approx`:

- `TestHaversineDistance::test_dakar_to_thies`
- `TestHaversineDistance::test_dakar_to_saint_louis`
- `TestEstimateFreightPrice::test_road_factor_applied`

At installation these tests and production code were left unchanged. The follow-up
repair updates obsolete scenarios, fixes fleet permissions, and adds regressions
without skips or failure exemptions. The successful frontend test is only
the root routing seam, not broad application behavior coverage.

Existing backend lint reports 112 violations. Black reports eighty files needing
formatting (excluding virtualenv/migrations). After repairing the isort section
name, import-order differences remain. Verification checks changed files only;
the installation does not silently reformat existing application code.

## Evidence and remaining manual validation

Local detailed logs are saved under `.aidlc/work/installation/` and ignored by Git.
Coverage and JUnit output is under `.aidlc/work/reports/`. The framework tests
exercise gate transitions, both client adapters, invalidation, scope, stale evidence,
review parsing/isolation, publication checks, local DB restrictions, and coverage
handling. Test approvals occur only in disposable fixture repositories.

Not claimed by this validation:

- Trusted hook execution or skill discovery in an actual interactive Codex/Claude
  session. Each user must review/trust the hooks; see [activation](aidlc.md).
- A genuine human approval, a real independent model review, or a completed feature.
- 90% overall coverage for the installation/application. The backend follow-up
  does establish a passing full backend suite and changed-line coverage for its fixes.
- Any GitHub write, commit, push, or deployment in the MESS checkout.

After reviewing the uncommitted installation, the human should commit it separately
before starting a real feature. Nonignored installation files otherwise count as
out-of-plan changes. Keep commit/delivery restrictions until explicitly authorized
to change them while no feature is active.
