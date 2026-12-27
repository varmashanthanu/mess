# AI-DLC in MESS

Use `$aidlc "feature requirement"` in Codex or `/aidlc feature requirement` in
Claude Code. Both use the same local state, templates, approval rules, verification,
and review engine. Resume with `$aidlc feature-id` or `/aidlc feature-id`.

## Setup

New engineers should follow the [local environment guide](engineering-onboarding.md).
It covers macOS, Ubuntu, and Windows through WSL2: Python version management,
Python 3.12/pip, nvm and pinned Node, project-local Angular, Docker/Compose,
PostgreSQL, Chrome, CLI sign-in, readiness checks, and troubleshooting.

For automatic setup, run `$dev-onboard` in Codex or `/dev-onboard` in Claude.
The skill executes those steps and pauses only for necessary permissions or manual
actions. Add `status` for read-only diagnosis. Run setup before starting a feature.

Provision a dedicated local PostgreSQL database with a name starting `mess_aidlc`
and a role allowed to create its test database. The runner accepts `POSTGRES_HOST`,
`POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD`.
Defaults are loopback, port 5432, database `mess_aidlc`, and the current OS username.
Only `127.0.0.1`, `localhost`, and `::1` are accepted. Never use a tunnel to a remote DB.

Set values in the launching shell or in ignored `backend/.env.test`; `ENV_FILE`
can select another environment file. The runner loads it without printing values.
Test settings isolate cache, Channels, Celery, email, and storage, and clear external
payment/SMS/push credentials. Tests must still mock external requests explicitly.

```sh
bash scripts/test_backend.sh --db-ready
bash scripts/test_backend.sh --check
bash scripts/test_backend.sh --migrations
bash scripts/test_backend.sh apps/orders/tests
```

## Enable hooks in each CLI

Start each CLI in this repository after installation. In Codex, use `/hooks` to
review and trust the definitions in `.codex/hooks.json`. In Claude, trust this
project and inspect `/hooks` to confirm `.claude/settings.json` has loaded the
prompt, pre-tool, and post-tool handlers. Restart the CLI if necessary to discover
the new skill. Never bypass hook trust to make a feature start.

The hook commands use `backend/.venv/bin/python` and resolve from the Git root,
so they also work when the CLI starts in a subdirectory. Codex supplies `turn_id`;
Claude supplies `prompt_id`. Both must supply session/cwd/event fields. Missing
fields fail closed with a compatibility error, rather than manufacturing an ID.
Claude Code 2.1.311 and Codex 0.180.0-alpha.5.1 were present during installation;
contract tests cover their documented shapes, not a live user approval in either UI.

The framework verifies a recent pre-tool receipt for the exact start command and
a matching prompt/session before creating feature state. If this check fails,
inspect hook registration and CLI compatibility. Do not run `approve_hook.py`
manually or write receipts/state files. Unit-test fixture events are not live proof.

## Approval sequence

1. INTENT explores the code, identifies scope, and resolves open questions.
2. Type `APPROVE INTENT <id>` as the entire message to approve the intent.
3. PLAN maps acceptance criteria to files, steps, tests, and rollout details.
4. Type `APPROVE PLAN <id>` as the entire message to allow planned edits.
5. EXECUTE implements/test-verifies the plan, then runs independent review.
6. After authorization to publish, draft delivery requires current full verification
   and review evidence. Type `APPROVE DELIVERY <id>` to allow marking the PR ready.

Editing approved intent or plan invalidates downstream approvals. New scope needs
an amendment and reapproval. `AIDLC PAUSE <id>` deactivates a feature; resume in the
other CLI before approving there. Only one feature is active per checkout.

After the review limit, `EXTEND REVIEW <id>` permits another round. The explicit
`APPROVE DELIVERY <id> WITH OPEN FINDINGS` override records outstanding findings;
it never waives full verification. Never auto-merge.

## Current commit and publication restrictions

`commits_enabled` and `delivery_enabled` in `.aidlc/config.json` are both **false**
for automated feature delivery in this installation. The guard blocks
feature commits and the delivery runner refuses publication. Do not enable either
setting during a feature or without the user's authorization.

The framework is published separately from gated feature work. Verification counts
all nonignored untracked changes, so start feature work from the reviewed framework
commit. Do not hide unrelated files with exclusions to make scope checks pass.
Explicit authorization to publish the onboarding branch does not enable automated
feature commits or delivery; those settings remain disabled.

## Verification and review

From the root, use `backend/.venv/bin/python .aidlc/bin/gate.py status` to inspect
state. Within EXECUTE, `verify.py` runs targeted checks; `verify.py --full` runs
full checks for the affected areas and the frontend production build. Ask the human
before the full feature run. Area lanes run concurrently; checks within a lane
run in order. Missing or stale reports and out-of-plan files fail verification.

Backend: local DB readiness, Django checks/migration drift, changed-file
flake8/Black/isort, and pytest. Frontend: pinned runtime, changed-file Prettier,
TypeScript, and headless Angular tests. Coverage uses Cobertura and LCOV with
repository-relative paths and a 90% changed-source-line floor. This is not a claim
that the existing application has 90% overall coverage.

`review.py` launches `codex exec` in a disposable read-only snapshot, including
when Claude is implementing. Codex must be installed and authenticated. It records
structured findings; stale/unavailable review is never clean. `pr_body.py` previews
the evidence-backed description. When separately enabled, `deliver.py draft` and
`deliver.py ready` perform checked GitHub operations. Confirm the intended GitHub
account before enabling publication.

Formatting only touches files edited by a tool. During active work, use direct
shell commands and supported CLI edit/read tools; unsupported tools, nested agents,
and scheduling tools are blocked. Broad recursive reads that might include secrets
must be narrowed to explicit safe paths. Hooks are workflow guardrails, not a
security sandbox: trusted test commands execute repository code. Keep CLI sandbox
protections enabled. Claude prompt hooks can also fire for automated inputs;
do not use background agents, scheduled prompts, or Code Mode as approval sources.

## Validation and known baseline failures

See [installation validation](aidlc-validation.md) for exact results and limits.
The backend baseline has been repaired: 143 tests pass, with no skips or
known-failure waivers. See [backend baseline fixes](backend-baseline-fixes.md).
Changed source coverage for the repair is 100%; full feature delivery still needs
current scope, verification, review, and genuine approval evidence.

Live interactive activation still requires the human: inspect/trust hooks, start
a small feature, confirm pre-plan edits are blocked, type actual approval prompts,
then confirm editing the approved plan invalidates approval. No synthetic approval
has been written to this checkout.

Hook contract references: [Codex hooks](https://learn.chatgpt.com/docs/hooks) and
[Claude hooks](https://code.claude.com/docs/en/hooks). Inspect the live payloads
again after upgrading either CLI; do not assume a changed contract is compatible.
