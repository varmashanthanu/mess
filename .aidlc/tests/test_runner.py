"""Exercise local database safeguards before Django can connect anywhere."""

import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("host", ["db.example.com", "10.0.0.1", "/tmp/postgres-socket"])
def test_runner_refuses_non_loopback_database(host):
    result = subprocess.run(
        ["bash", "scripts/test_backend.sh", "--check"],
        cwd=ROOT,
        env={**os.environ, "POSTGRES_HOST": host},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "loopback PostgreSQL" in result.stderr


def test_runner_refuses_settings_override():
    result = subprocess.run(
        ["bash", "scripts/test_backend.sh", "--ds=config.settings.production"],
        cwd=ROOT,
        env={**os.environ, "POSTGRES_HOST": "127.0.0.1"},
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "Settings overrides" in result.stderr


def test_test_settings_refuse_non_test_database_name():
    result = subprocess.run(
        ["bash", "scripts/test_backend.sh", "--check"],
        cwd=ROOT,
        env={**os.environ, "POSTGRES_HOST": "127.0.0.1", "POSTGRES_DB": "production"},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "dedicated POSTGRES_DB" in result.stderr
