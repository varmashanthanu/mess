# AI-DLC implementation plan for MESS

> Implementation completed in this checkout; see [validation](docs/aidlc-validation.md)
> and [setup](docs/aidlc.md). The survey below records the pre-implementation state.

## Scope and current status

Clone and review completed. Implementation has not started. The original
`aidlc-lite-build-prompt.md` is reference material; its embedded instructions were
not treated as permission to start a feature, create branches, or publish work.
Nothing inside Ruff Day Services was edited or executed.

MESS was cloned directly into `/Users/mercoraccount/Documents/mess` from
`https://github.com/varmashanthanu/mess.git`. The checked-out default branch is
`master`, at `f4b5f40b750ed2ab3393944b3d5111cc31809967`. The original prompt was
preserved. Tracked application files remain unchanged.

## What to carry over

The reference implementation is in
`/Users/mercoraccount/Documents/ChatGPT/Magnolia 2/ruffdayservices.com`.

Use its implemented workflow as the starting point, with the original prompt as
design context:

- INTENT → human approval → PLAN → human approval → EXECUTE → human delivery
  approval → DONE. Preserve pause, resume, amendments, and review extensions.
- Bind approvals to document contents and verification/review to the current diff.
- Restrict edits to planned files; protect framework files and generated evidence.
- Require live hooks before starting a feature. Do not substitute agent-written
  approval records when hooks are unavailable.
- Preserve deterministic verification, changed-line coverage, independent review,
  and evidence-backed PR descriptions.
- Carry over `evidence.py` and `deliver.py`, which extend the original prompt with
  checked evidence and publication operations. Never auto-merge.
- Keep feature state local and ignored. Do not copy Ruff Day workspaces, approvals,
  reports, environment files, virtual environments, or deployment configuration.

The reference contains ten Python runtime modules, five framework test files,
templates, policies, review schema/prompt, a Codex skill, and Codex hook registration.
This is an adaptation of an existing framework, not a single prompt installation.

## Repository findings

| Area | Observed in MESS | Adaptation |
| --- | --- | --- |
| Backend | Django/DRF, PostgreSQL, Redis, Celery, Channels; `backend/config`, `backend/core`, seven apps under `backend/apps` | Map the actual settings and application layout |
| Dependencies | `backend/requirements/base.txt` pins Django 6.0.6; README still says Django 5.0 | Treat manifests/code as authoritative; validate dependency compatibility |
| Python | Container files use Python 3.12; default shell Python is 3.9.6, with Homebrew 3.12 available | Use an explicit project Python 3.12 environment; never rely on bare system Python |
| Backend tests | pytest/pytest-django; nine test modules, shared fixtures in `backend/conftest.py`; `make test` uses Docker | Preserve fixtures and test classes; add a reliable local test runner |
| Backend formatting | Black + isort; flake8; settings in `backend/setup.cfg` | Keep existing tools, replacing Ruff-specific commands in the copied formatter/config |
| Backend coverage | No pytest-cov or diff-cover in development requirements | Add pinned, compatible development dependencies |
| Environment | `config/settings/env.py` uses `ENV_FILENAME`; database uses individual `POSTGRES_*` fields | Adapt the runner; do not transplant Ruff Day's DATABASE_URL assumptions |
| Frontend | Angular 18.2, TypeScript 5.5, Karma/Jasmine, npm lockfile | Preserve this stack and configure explicit LCOV output |
| Frontend checks | No Prettier/ESLint dependency or lint script | Add Prettier for scoped formatting; defer ESLint adoption to separate work |
| Frontend tests | Only `app.component.spec.ts`; it references removed `AppComponent.title` and starter-page markup | Confirm baseline failure and repair tests to match real behavior before claiming full verification |
| Node | Current shell resolves Node 24.24.0; npm is not on this execution PATH; repo has no Node pin | Select a supported Angular 18 runtime and make Node/npm resolution explicit |
| Branch/CI | Default branch `master`; merge commits from PRs; no tracked `.github` workflows | Use `master`; do not assume Ruff Day's `develop` branch or CI setup |
| Context | No tracked AGENTS.md, CLAUDE.md, or AI-DLC setup | Add accurate MESS-specific guides |

The app covers accounts/workspaces, fleet, orders, tracking, payments, messaging,
and notifications. Context and testing guidance should emphasize permissions,
workspace/ownership scoping, order transitions, payment side effects, and mocked
external services. Do not copy coaching/billing or landing-site guidance.

## Codex and Claude compatibility

Installed CLIs reported `codex-cli 0.180.0-alpha.5.1` and Claude Code `2.1.311`.
The copied hook contract is not yet proven live with either installed CLI.

The reference guard recognizes `Bash` and `apply_patch`, requires a `turn_id` in
every hook payload, and rejects other tools while active. It protects `.codex`
and `.agents`, but does not yet include `.claude` in its protected paths. Its
format hook also assumes Codex-style patch inputs. Copying those files unchanged
would not establish working Claude support.

Recommended design:

1. Keep one shared workflow/state engine and one canonical procedure.
2. Provide `.agents/skills/aidlc/SKILL.md` for `$aidlc` in Codex and a thin
   `.claude/skills/aidlc/SKILL.md` entry point for `/aidlc` in Claude.
3. Register hooks separately in `.codex/hooks.json` and `.claude/settings.json`.
4. Normalize each CLI's documented payloads at the boundary. Support its actual
   read, edit, write, patch, and shell tools with the same phase/path restrictions.
   Preserve safe code exploration during INTENT; reject unsupported mutation tools.
5. Verify available human/session/subagent identifiers, blocking behavior, and
   tool inputs using the installed versions. Do not invent missing event fields
   or weaken approval provenance to make an adapter work.
6. Protect `.claude` configuration and exclude it appropriately from independent
   review snapshots, alongside the existing framework protections.
7. Keep Codex as the independent review runner initially, even when Claude is the
   implementer. The existing review runner explicitly supports `codex exec`.
8. Prove hook liveness and actual blocking in each CLI. Unit fixtures alone do
   not prove that a real session has registered or trusted the hooks.

Claude documentation supports project skills and hook registration; installed-version
behavior still needs validation:
[skills](https://code.claude.com/docs/en/skills),
[hooks](https://code.claude.com/docs/en/hooks).

## Proposed implementation sequence

### 1. Establish a runnable baseline

Create the project Python environment and install the existing application
dependencies; select and pin a compatible Node runtime and install with `npm ci`.
Use local test PostgreSQL and controlled test settings for Redis/Celery/network
side effects. Do not start a production stack or contact payment providers.

Run backend collection/tests, Django checks and migration checks, frontend types,
headless tests, and the production build. Record failures and duration. Validate
Black/isort/flake8 behavior on the existing tree without reformatting it.

Resolve infrastructure blockers and the obsolete Angular spec with focused changes.
Any additional application defect should be reported separately rather than hidden
by test skips or blanket exclusions. Runtime compatibility remains to be tested.

### 2. Port the core framework and CLI adapters

Copy and adapt the reference `.aidlc/bin`, templates, policies, review assets,
framework tests, and ignore rules. Configure `master` and MESS paths. Implement
both CLI entry points and hook adapters, with tests for phase enforcement,
approval invalidation, subagent exclusion, tool coverage, and session resume.

Keep publishing disabled until verification and delivery checks are validated.
Use an isolated fixture repository for framework tests rather than editing MESS
application files to simulate approval or publication.

### 3. Wire verification and formatting

Add `scripts/test_backend.sh` with explicit environment loading and local database
validation. Preserve MESS's `POSTGRES_*` settings and ensure database safety checks
run before test database creation. Add pytest-cov and diff-cover.

Configure these lanes, with commands resolved to the project runtimes:

- Backend: local DB readiness; `manage.py check`; migration drift check;
  changed-file `flake8`, `black --check`, and `isort --check-only`; targeted pytest
  with Cobertura and JUnit reports.
- Frontend: runtime check; changed-file Prettier; `tsc --noEmit -p tsconfig.app.json`;
  headless Angular tests with LCOV; production build for full verification.

Use `.aidlc/work/reports` for fresh, ignored reports and normalize backend/frontend
paths. Enforce 90% changed-source-line coverage with narrowly documented wiring
exclusions. A changed source file missing from reports must fail. Preserve targeted
test fallback, cache binding, parallel lanes, and required full delivery verification.

Adapt the format hook to Black/isort and Prettier, scoped to files actually edited.
Do not introduce repository-wide formatting churn.

### 4. Review, delivery, and context

Validate the independent reviewer against MESS context and public behavior. Test
stale evidence rejection and draft/ready operations with mocked GitHub calls;
inspect generated PR bodies without publishing a real PR during installation.
Verify the intended GitHub account and repository permissions before later delivery.

Add a concise root `AGENTS.md`, a `CLAUDE.md` pointer, and guides for backend config,
core, seven apps, frontend, core services/guards, and shared UI. Add feature-level
guides only where distinct rules justify them. Check all referenced paths.

### 5. Live acceptance demonstration

In each CLI, demonstrate: skill discovery; live hook attestation; rejection of
pre-plan edits and out-of-plan edits; a genuine human approval; approval invalidation
after changing the approved document; pause/resume; verification; and independent
review. Use a small agreed feature after installation. Publishing remains a separate
explicit action; never fabricate human prompts for the demonstration.

## Expected file groups

- `.aidlc/`: ten runtime scripts, config, ignore rules, two templates, two policies,
  review prompt/schema, existing framework tests plus adapter cases.
- `.agents/skills/aidlc/SKILL.md`, `.codex/hooks.json`.
- `.claude/skills/aidlc/SKILL.md`, `.claude/settings.json`.
- `scripts/test_backend.sh`, backend development requirements, and test settings
  if required to isolate local services.
- Frontend runtime pin, package/lock updates, Prettier configuration, explicit Karma
  coverage configuration, and the existing component spec baseline repair.
- Root and area context guides; a short setup/use guide.

The original prompt's approximate twenty-file target is already exceeded by the
working reference implementation. Reuse its structure and keep adapters small;
do not add deployment tooling or a new orchestration service.

## Validation completed and remaining

Completed: remote/default-branch discovery, clone and clean tracked diff check,
manifest/configuration and representative test inspection, source framework/skill
inspection, CLI version checks, and Claude documentation lookup. Inventory found
only the tracked environment example; no secret environment file was opened.

Not completed: application dependency installation, test execution, coverage baseline,
formatter baseline, live hook-contract validation, or independent review execution.
No passing test or operational gate claim is made by this plan.

Key inspection commands included `git ls-remote --symref ... HEAD`, `git clone`,
`git status --short`, `git diff --exit-code`, `git ls-files`, `git log -3 --oneline`,
`rg --files --hidden` with exclusions, focused `cat`/`sed`/`rg` reads,
`codex --version`, `claude --version`, `python3 --version`, and `node --version`.
