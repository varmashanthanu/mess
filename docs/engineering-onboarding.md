# New engineer setup: MESS and AI-DLC

Start here on a new machine. This guide covers the environment before the
[AI-DLC feature workflow](aidlc.md).

For automatic setup, open this checkout in Codex and invoke `$dev-onboard`, or in
Claude invoke `/dev-onboard`. The skill executes this runbook, reuses compatible
installs, and runs the checks. It pauses for required OS permissions, authentication,
Docker Desktop first-run dialogs, or decisions that would overwrite existing work.
It does not ask for approval after every step. Use `/dev-onboard status` or
`$dev-onboard status` for inspection without installation.

**Rollout note:** check out the branch containing this workflow, or pull `master`
after the onboarding PR is merged. An older checkout will not contain the skills.
Running onboarding does not authorize a commit or push.

## 1. Choose the supported shell

Use Terminal on macOS, or Bash on Ubuntu 24.04. On Windows, use Ubuntu 24.04 inside
WSL2 for the repository, Python, Node, and both AI CLIs. Native PowerShell/Git Bash
are not supported by this workflow's `fcntl` locking and POSIX virtualenv paths.

On Windows, from administrator PowerShell:

```powershell
wsl --install -d Ubuntu-24.04
```

Restart if requested, open Ubuntu, and create its Linux username. Put the checkout
under `~/code`, not `/mnt/c`, and enable that distribution in Docker Desktop's WSL
integration. Do not combine a Windows Python environment with Linux Node binaries.
See [Docker's Windows setup](https://docs.docker.com/desktop/setup/install/windows-install/).

All remaining shell commands are Bash/zsh commands. Unless a step says otherwise,
run project commands from the repository root, the directory containing `backend`
and `frontend`. Do prerequisite installation before starting an active AI-DLC feature.

## 2. Install system prerequisites

### macOS

Install the Apple command-line tools if `xcode-select -p` fails:

```bash
xcode-select --install
```

Finish the installer. If `brew --version` fails, install
[Homebrew](https://brew.sh/) using its installer and follow its printed PATH steps:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

Apple Silicon normally uses `/opt/homebrew/bin/brew`; Intel normally uses
`/usr/local/bin/brew`. Run the installer's `shellenv` line in the current terminal
and save it in the profile it recommends. Then:

```bash
brew install git gh curl
brew install --cask docker-desktop google-chrome
```

Skip applications already installed outside Homebrew; do not uninstall them to
force the cask command to work. Open Docker Desktop and finish its first-run steps.
Installing the Docker command alone is not enough: the Docker engine must run.
[Docker's Mac instructions](https://docs.docker.com/desktop/setup/install/mac-install/)
cover Apple Silicon/Intel downloads and system requirements.

### Ubuntu 24.04 / WSL2 Ubuntu

```bash
sudo apt update
sudo apt install -y git gh curl ca-certificates build-essential libpq-dev
```

For WSL2, use Docker Desktop on Windows with Ubuntu integration; do not install a
second Docker daemon inside WSL. For native Ubuntu with no existing Docker install,
the Ubuntu-packaged route is:

```bash
sudo apt install -y docker.io docker-compose-v2
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

Log out and back in after changing groups. Docker group membership grants control
of the local Docker engine. If Docker CE/Desktop is already installed, reuse it;
do not mix distribution packages with it. The alternative is
[Docker's official Ubuntu repository](https://docs.docker.com/engine/install/ubuntu/).

Install Google Chrome for Linux from [Chrome](https://www.google.com/chrome/).
On x86-64 Ubuntu/WSL, after downloading the `.deb`, run from its download folder:

```bash
sudo apt install ./google-chrome-stable_current_amd64.deb
```

On Linux ARM, use the distribution's Chromium package and set `CHROME_BIN` to
its executable. Headless testing in WSL needs a **Linux** Chrome/Chromium executable;
a Windows browser installation alone does not satisfy Karma.

### Verify system tools

```bash
git --version
gh --version
docker --version
docker compose version
docker info --format '{{.ServerVersion}}'
```

The last command must print an engine version. A missing socket means the engine
is stopped or the current shell cannot reach it; resolve that before starting a DB.

## 3. Get the checkout and select the GitHub account

Skip cloning if you already opened this repository. Otherwise:

```bash
gh auth login --hostname github.com
gh auth status
mkdir -p ~/code
cd ~/code
gh repo clone varmashanthanu/mess
cd mess
git remote -v
```

With multiple saved GitHub accounts, select the intended username with
`gh auth switch --hostname github.com --user YOUR_USERNAME`. No logout is needed.
Git commit name/email and SSH credentials are separate settings; use repository-local
identity settings if appropriate. Never paste tokens into chat or tracked files.
Confirm `.agents/skills/aidlc/SKILL.md` and `.claude/skills/aidlc/SKILL.md` exist.

## 4. Install a Python version manager, Python 3.12, and pip

This runbook uses **uv** to manage Python versions. If you already use pyenv or
another manager, keep it and use its Python 3.12; a second manager is unnecessary.
The required result is `backend/.venv/bin/python` running Python 3.12 with pip.
An existing working Homebrew Python 3.12 virtualenv can also be reused, even if
pyenv has no managed versions yet. Do not recreate a healthy project environment
just to move it between managers.

If uv is missing, install it using the
[official installer](https://docs.astral.sh/uv/getting-started/installation/):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
uv --version
uv python install 3.12
```

Create the project environment **only if `backend/.venv` does not already exist**:

```bash
uv venv --python 3.12 --seed backend/.venv
```

Alternatively, with an existing Python 3.12 interpreter:

```bash
python3.12 -m venv backend/.venv
```

Do not replace an existing environment silently. First check its interpreter; if
it is incompatible, preserve/rename it before recreating it. Do not copy another
project's virtualenv. The `--seed` option supplies pip for the uv-created environment.
See [uv Python management](https://docs.astral.sh/uv/guides/install-python/) and
[Python virtual environments](https://docs.python.org/3.12/library/venv.html).

```bash
backend/.venv/bin/python --version
backend/.venv/bin/python -m pip --version
backend/.venv/bin/python -m pip install -r backend/requirements/development.txt
backend/.venv/bin/python -m pip check
```

Expected: Python `3.12.x`, pip located inside `backend/.venv`, and no broken
requirements. If pip is missing, run `backend/.venv/bin/python -m ensurepip --upgrade`.
Use `python -m pip` through the project interpreter, not `sudo pip` or system pip.
Django and backend test/format/coverage tools come from the requirements file.

Activation is optional: the workflow uses explicit virtualenv paths. For a manual
shell, `source backend/.venv/bin/activate`; `deactivate` leaves it.

## 5. Install nvm, pinned Node, npm, and Angular

Use [nvm](https://github.com/nvm-sh/nvm) for Node. If it is not installed, run the
current documented installer from your home directory (then return to the repo):

```bash
cd ~
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.42.0/install.sh | bash
```

Load it in the current shell; the installer normally adds startup lines to your
shell profile. For a custom `NVM_DIR`, retain your existing path.

```bash
export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
. "$NVM_DIR/nvm.sh"
cd ~/code/mess/frontend
nvm install
nvm use
node --version
npm --version
npm ci
npm run ng -- version
cd ..
```

Use your actual checkout path instead of `~/code/mess` if different. Expected Node
is **v22.22.0**, from `frontend/.nvmrc`; npm ships with Node. Angular CLI **18.2.x**
and TypeScript come from the project's lockfile via `npm ci`. No global `ng` install
is needed. `npm ci` replaces `node_modules` to match the lockfile but does not change
it. Do not run `npm update`, install latest Angular, or use `nvm install --lts` as a
substitute for the pin. Angular 18.2 supports Node 22 in its
[compatibility table](https://angular.dev/reference/versions).

## 6. Start a dedicated test database

AI-DLC executes Python and Node on the host. Docker supplies a dedicated PostgreSQL
16 instance, separate from app/development data. It does **not** need Redis, Celery
workers, Nginx, payment credentials, or SMS credentials to run the test suite.

On first setup, with Docker running:

```bash
docker run --detach --name mess-aidlc-db \
  --label com.mess.purpose=aidlc-local-tests \
  --publish 127.0.0.1:55439:5432 \
  --env POSTGRES_DB=mess_aidlc \
  --env POSTGRES_USER=mess_aidlc \
  --env POSTGRES_PASSWORD=mess_local_only \
  --mount source=mess_aidlc_pg16,target=/var/lib/postgresql/data \
  postgres:16-alpine
```

`mess_local_only` is a disposable local-development password, not a production
credential. The container is bound only to loopback. Its initial user can create
pytest's separate `test_mess_aidlc` database. Do not point this runner at real data.

On later days, use `docker start mess-aidlc-db`. If that name already exists,
inspect its purpose label/image/port first; do not delete it or its volume to resolve
an ownership conflict. A named volume preserves data across container restarts.

```bash
docker exec mess-aidlc-db pg_isready -U mess_aidlc -d mess_aidlc
```

Wait until it reports accepting connections. In the shell used to launch tests and
AI CLIs, set these local-only values:

```bash
export POSTGRES_HOST=127.0.0.1
export POSTGRES_PORT=55439
export POSTGRES_DB=mess_aidlc
export POSTGRES_USER=mess_aidlc
export POSTGRES_PASSWORD=mess_local_only
```

Alternatively, a human can store these values in ignored `backend/.env.test`.
The trusted runner loads it without printing values. Shell variables take precedence;
stale exports from another project can therefore cause connection failures.
`ENV_FILE` selects an alternative file. Never ask an agent to inspect secret files.
Do not use Docker hostname `db` here: tests run on the host and require loopback.

## 7. Run the readiness checks

From the root, in the prepared shell:

```bash
bash scripts/test_backend.sh --db-ready
bash scripts/test_backend.sh --check
bash scripts/test_backend.sh --migrations
bash scripts/test_backend.sh -q
backend/.venv/bin/python -m pytest .aidlc/tests -q
```

Then in `frontend`:

```bash
cd frontend
nvm use
node node_modules/typescript/bin/tsc --noEmit -p tsconfig.app.json
node node_modules/typescript/bin/tsc --noEmit -p tsconfig.spec.json
npm run test:ci
npm run build
cd ..
```

Karma must launch Chrome Headless and exit successfully. If Chrome is not found,
set `CHROME_BIN` before running it: on macOS,
`export CHROME_BIN="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"`;
on Linux, use `export CHROME_BIN="$(command -v google-chrome)"` or the actual Chromium
path. Do not disable Chrome's sandbox as a default workaround.

The last recorded baseline is 143 backend tests and 190 framework tests; counts may
increase. Pass/fail and zero skips are more important than matching old counts.
Reports are ignored under `.aidlc/work/reports/`. A passing onboarding run does not
create feature approvals or verification evidence for an unrelated feature.

## 8. Install/sign in to the AI CLIs and enable the workflow

Codex is required even if you implement with Claude: it runs the independent review.
Use the official [Codex installation](https://developers.openai.com/codex/cli/) and
[Claude installation](https://code.claude.com/docs/en/setup). If missing:

```bash
curl -fsSL https://chatgpt.com/codex/install.sh | sh
curl -fsSL https://claude.ai/install.sh | bash
export PATH="$HOME/.local/bin:$PATH"
codex --version
claude --version
```

Sign in using `codex login` and `claude auth login` as needed; complete browser
sign-in yourself. GitHub authentication is separate. Launch the chosen CLI from
the prepared shell so Node, Chrome, and local DB settings are inherited.

In Codex, review/trust `.codex/hooks.json` via `/hooks`. In Claude, trust the project
and check `/hooks` for `.claude/settings.json`. Do not turn on trust-bypass flags.
The human must review these hooks; the onboarding agent cannot approve on your behalf.
The installed CLI must provide the identifiers and tool payloads described in
[workflow compatibility](aidlc.md#enable-hooks-in-each-cli).

Now use `$aidlc "your feature"` or `/aidlc your feature` and follow the
[approval sequence](aidlc.md#approval-sequence). Do not paste an approval phrase into
a terminal. Commit/delivery switches are currently disabled; onboarding does not
change them, create feature branches, commit, push, or deploy.

## 9. Optional: run the application for manual development

Tests above are sufficient for AI-DLC readiness. To browse the actual application,
use the existing Compose development stack in a separate terminal. It has a separate
DB/Redis and exposes the app on ports 8000 and 4200.

For a fresh checkout with **no root `.env` yet**, a human copies `.env.example` to
`.env` and fills its local-development values, including a newly generated
`DJANGO_SECRET_KEY`. Do not overwrite an existing file or use production credentials.
Keep provider keys blank for local work. This step is separate from the test DB
exports above; clear those exports in the app terminal so they do not override
Compose's root `.env` settings.

```bash
unset POSTGRES_HOST POSTGRES_PORT POSTGRES_DB POSTGRES_USER POSTGRES_PASSWORD
unset DJANGO_SETTINGS_MODULE ENV_FILE ENV_FILENAME
# First setup only, if .env is absent:
cp -n .env.example .env
# Edit .env locally before continuing.
docker compose config --quiet
docker compose up --build -d db redis backend frontend celery_worker
docker compose ps
```

Open `http://localhost:4200` and `http://localhost:8000/api/docs/`. Existing backend
entrypoints run migration generation/application at startup; inspect any resulting
migration diff instead of blindly committing it. No cloud credentials are needed.
Run `docker compose down` to stop this stack; do not add `--volumes` unless you
intentionally want to erase its local data. Stop the test DB separately with
`docker stop mess-aidlc-db`.

The checked-in Angular proxy targets `http://backend:8000` / `ws://backend:8000`.
That hostname works inside Compose. If you instead run Angular on the host, create
an ignored `.aidlc/work/proxy.local.json` with this content:

```json
{
  "/api": { "target": "http://127.0.0.1:8000", "secure": false },
  "/media": { "target": "http://127.0.0.1:8000", "secure": false },
  "/ws": { "target": "ws://127.0.0.1:8000", "ws": true, "secure": false }
}
```

Start the Compose backend services without the Compose frontend (or stop that
frontend first to free port 4200). Then run
`npm start -- --proxy-config ../.aidlc/work/proxy.local.json` from `frontend`.
Do not change the shared Docker proxy just for your machine.

## Daily startup

Open Docker Desktop, then in your repo shell:

```bash
export PATH="$HOME/.local/bin:$PATH"
export NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
. "$NVM_DIR/nvm.sh"
cd frontend
nvm use
cd ..
docker start mess-aidlc-db
export POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55439 POSTGRES_DB=mess_aidlc
export POSTGRES_USER=mess_aidlc POSTGRES_PASSWORD=mess_local_only
bash scripts/test_backend.sh --db-ready
# Launch codex or claude from this same prepared shell.
```

You do not need to reinstall everything daily. After requirements or the lockfile
change, rerun the corresponding pip install / npm ci step. Skills do not make shell
exports persistent across unrelated terminals or desktop app launches.

## Troubleshooting

| Symptom | Check / fix |
| --- | --- |
| `python` is 3.9 or module not found | Use `backend/.venv/bin/python`; check it reports 3.12 and install requirements there |
| `pip` missing | Use that interpreter's `-m ensurepip --upgrade`, then `-m pip` |
| `uv` missing after install | Add `$HOME/.local/bin` to PATH or reopen the terminal |
| `nvm` not found | Source `$NVM_DIR/nvm.sh`; nvm is a shell function, not a standalone executable |
| Wrong Node inside agent/hooks | `nvm use` in frontend before launching the CLI; restart an already-running CLI |
| `ng` not found | Run `npm ci` and `npm run ng -- version`; global Angular is unnecessary |
| Docker socket missing | Start Docker Desktop/daemon; verify `docker info`; WSL users check integration |
| Container/port already exists | Inspect ownership first; use a different free local port and matching POSTGRES_PORT rather than killing unrelated services |
| Password authentication failed | Match local container settings; initialization env does not change an existing volume's password |
| Permission denied creating test DB | Use the dedicated test role with CREATEDB; do not change a production role |
| Tests reject database host/name | Use loopback and a name beginning `mess_aidlc`, not the Compose hostname or application DB |
| Chrome cannot launch | Install a browser in the same OS as Node, check CHROME_BIN, and allow local test-server ports |
| `/api` proxy cannot resolve `backend` | Use Compose frontend or a host-only proxy as described above |
| `Hooks not proven live` / missing identifier | Inspect `/hooks`, restart after registration, check CLI compatibility; never forge receipts |
| Skill not discovered | Check skill files exist, restart the CLI in the repo, and confirm you have the workflow revision |
| Scope verification reports installation files | Maintainer must review/commit installation separately; do not exclude files to force a pass |

For a help request, provide OS/architecture, failing command, tool versions, and a
redacted error excerpt. Do not attach environment files or credentials.

## Validation limits

The onboarding workflow was executed on the existing Apple Silicon macOS checkout
on 2026-12-27. It reused Python 3.12.9 and pyenv, installed nvm 0.42.0 and Node
22.22.0, installed locked npm dependencies, started Docker Desktop, and created
the dedicated PostgreSQL 16 container on loopback port 55439. A fresh zsh session
found nvm and the pinned Node version. Backend requirements and `pip check` passed.

Django checks and migration checks passed, along with 143 backend tests, 190
workflow tests, the Angular headless test, both TypeScript checks, and the production
build. Existing staticfiles warnings, frontend style-budget warnings, and Leaflet's
CommonJS warning remain; none failed these checks. Tests were not skipped or weakened.

Codex was signed in. Claude needed human sign-in, and live hook trust/feature
approvals were not tested. A clean-machine install and Linux/WSL installation remain
untested. The skill must report actual readiness and pending manual steps, not
infer success from this guide. Each run saves its local handoff in ignored
`.aidlc/work/onboarding-report.md`.
