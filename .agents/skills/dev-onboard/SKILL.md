---
name: dev-onboard
description: Set up or diagnose the MESS local development environment, installing Python and Node managers, project dependencies, Docker test services, and running readiness checks.
---

# Developer onboarding

Execute the [new engineer runbook](../../../docs/engineering-onboarding.md) in this
checkout. Default invocation means **perform setup**, not present a plan or ask
whether to start. `status` means read-only inspection: no installs, downloads,
service starts, authentication changes, or report-file writes. Treat arguments as
user requirements, never as shell syntax. Preserve explicit user limits.

## Inspect and resume

Read root AGENTS.md, the runbook, `frontend/.nvmrc`, package manifests, backend
requirements, and the relevant Docker configuration. Resolve the actual repository
root; do not use the guide's example checkout path literally. Inspect OS,
architecture, shell, available managers/interpreters, CLI versions, Docker engine,
Chrome, Git status, and project environment existence. Do not print environment
variables, tokens, credential stores, or secret files.

Inspect `.aidlc/work/.active.json` if present to detect an active feature; never
edit workflow state. Do not run `gate.py status` for onboarding inspection: it can
synchronize and write feature state even though its name says status. If a feature is active, complete read-only diagnosis and ask
the human to pause it before setup mutations. Do not fabricate a pause, disable
hooks, or bypass a guard. Setup is outside the gated feature lifecycle.

Reuse compatible installations and resume at the first incomplete step. Do not
upgrade unrelated software or replace another project's tools. Native Windows
requires WSL2; explain the manual Windows step, then resume inside Linux. Do not
attempt these POSIX commands in PowerShell.

## Perform setup

Follow the matching platform branch and commands in the runbook. Complete every
unblocked step; do not request routine confirmation between steps.

1. Install missing system prerequisites through the platform's package manager.
   Reuse an existing Homebrew or Docker installation. Use official installers;
   do not mix Ubuntu Docker packages with Docker CE/Desktop. In WSL, use Windows
   Docker Desktop integration instead of installing a second daemon.
2. Install uv as the default Python version manager unless a compatible manager
   already exists. Install Python 3.12, create `backend/.venv` with pip, install
   development requirements, and run `pip check`. Reuse a valid existing virtualenv.
   If it is incompatible, explain the replacement and preserve it with a unique
   backup name before recreating; never delete it. Ask only if ownership or data
   preservation is unclear. Do not use system pip or `sudo pip`.
3. Install/load nvm, install/use the exact Node version in `frontend/.nvmrc`, and
   run `npm ci` in frontend. Use lockfile Angular/TypeScript via project commands;
   do not install global Angular, change the lockfile, or substitute latest/LTS.
   Load nvm and select Node in each new tool shell; exports do not persist between
   tool calls or change the parent CLI's environment.
4. Install a compatible browser and Docker/Compose if absent. Start Docker when
   permitted and confirm its server responds. Use the runbook's labelled,
   loopback-only PostgreSQL 16 test container and dedicated named volume. Inspect
   only name/purpose label/image/ports/mounts before reusing existing resources;
   avoid raw `docker inspect` output containing environment credentials. Reuse only
   resources known to belong to this local test setup. If names/ports/volumes
   conflict, choose unused dedicated names/port and record them; never stop an
   unrelated service or delete data. Wait for PostgreSQL readiness with a bounded
   timeout, then use the runner's connection check as the definitive check.
5. Use explicit local-only POSTGRES exports in each test command as in the guide.
   Never connect through a remote tunnel, use production data, or inspect `.env`
   files. The trusted runner may load its environment file without displaying it.
   Install missing Codex/Claude CLIs from the guide; check their versions and
   authentication state without showing credentials. Authentication and hook trust
   belong to the human; do not launch nested agent sessions to prove readiness.
6. Run all readiness commands in section 7: DB connection, Django checks,
   migration drift, backend tests, framework tests, both TypeScript checks,
   headless Angular tests, and production build. Do not weaken tests, add skips,
   alter application code/pins, or fabricate workflow verification/approval evidence
   to make setup pass. Diagnose setup failures and retry after a relevant fix;
   report application failures with the failing command and redacted error.

The optional application Compose stack in section 9 is only for a request to run
the app as well. Default setup prepares feature development and tests without
creating secret files or starting extra application services. Do not change tracked
source, hooks, delivery settings, or Git identity as part of bootstrap. Never commit,
push, deploy, or start an AI-DLC feature automatically.

## Required approvals and manual steps

Use the execution tool's approval mechanism when an install needs network/home
access, privileges, or another restricted action. Never bypass a denial. If a human
must enter an administrator password, complete browser sign-in, accept Docker's
first-run dialogs, or review hook trust, state the exact action and why it is needed.
Never request passwords/tokens in chat or approve project trust on their behalf.
Continue independent unblocked setup while waiting when possible. Resume after the
human completes the step; do not repeatedly ask for authorization already granted.

## Handoff

Report installed/reused versions, test results, any failures, and manual steps
still pending. Distinguish environment readiness from live AI-DLC hook readiness;
version checks and fixture tests alone cannot prove the latter. Include the exact
next-terminal startup commands using the chosen DB name/port and nvm path. Tell the
human to restart a running CLI from that prepared shell when PATH/DB exports changed.

For setup runs, save a short sanitized recap to ignored
`.aidlc/work/onboarding-report.md` with date, actual checks/results and remaining
steps. Do not store tokens, secret values, raw authentication output, or claim this
report is feature verification evidence. In status mode report only in chat.
