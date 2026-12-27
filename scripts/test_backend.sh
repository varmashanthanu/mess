#!/bin/bash
set -euo pipefail
repo_root="$(cd "$(dirname "$0")/.." && pwd)"
python_bin="$repo_root/backend/.venv/bin/python"
env_file="${ENV_FILE:-$repo_root/backend/.env.test}"
if [[ ! -x "$python_bin" ]]; then
    echo 'Create backend/.venv with Python 3.12 and install development requirements.' >&2
    exit 2
fi
if [[ -f "$env_file" && "${AIDLC_ENV_LOADED:-}" != 1 ]]; then
    exec "$python_bin" -m dotenv -f "$env_file" run --no-override \
        env AIDLC_ENV_LOADED=1 bash "$repo_root/scripts/test_backend.sh" "$@"
fi
export PYTHON_DOTENV_DISABLED=1 PYTHONDONTWRITEBYTECODE=1
export DJANGO_SETTINGS_MODULE=config.settings.test
export COVERAGE_FILE="$repo_root/.aidlc/work/reports/.coverage"
mkdir -p "$repo_root/.aidlc/work/reports"
cd "$repo_root/backend"
# Reject a remote DB before Django or pytest can create any connection.
case "${POSTGRES_HOST:-127.0.0.1}" in
    127.0.0.1|localhost|::1) ;;
    *) echo 'AI-DLC tests require loopback PostgreSQL.' >&2; exit 2 ;;
esac
case "${1:-}" in
    --db-ready)
        exec "$python_bin" -c 'import django; django.setup(); from django.db import connection; connection.ensure_connection(); print("Local PostgreSQL ready")' ;;
    --check) exec "$python_bin" manage.py check ;;
    --migrations) exec "$python_bin" manage.py makemigrations --check --dry-run ;;
esac
# Do not accept CLI settings overrides that would bypass local-only test settings.
for arg in "$@"; do
    case "$arg" in
        --ds|--ds=*|--settings|--settings=*|-o|--override-ini|--override-ini=*)
            echo 'Settings overrides are not accepted by the local test runner.' >&2; exit 2 ;;
    esac
done
exec "$python_bin" -m pytest -p no:cacheprovider --cov=. \
    --cov-report="xml:$repo_root/.aidlc/work/reports/backend.xml" \
    --junitxml="$repo_root/.aidlc/work/reports/backend-junit.xml" "$@" --ds=config.settings.test
