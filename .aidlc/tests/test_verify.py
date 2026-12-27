"""Verification behavior, using disposable state and real subprocess lanes."""

import subprocess
import sys
from pathlib import Path

import format_hook
import lib
import pytest
import verify
from test_gates import execute, plan_data, tool
from test_gates import repo as repo_fixture

repo = repo_fixture


def test_scope_checks_deleted_and_untracked_paths(repo):
    with pytest.raises(lib.Error, match="outside approved"):
        verify.scope_check(
            repo, plan_data(), ["backend/code.py", "deleted.py", "new.py"]
        )
    assert verify.scope_check(repo, plan_data(), ["backend/code.py"]) == [
        "Planned test not touched: backend/tests.py"
    ]


def test_context_deleted_path_and_relative_reference(repo):
    (repo / "backend/AGENTS.md").write_text("Read `old.py` for the contract.\n")
    with pytest.raises(lib.Error, match="still references"):
        verify.context_check(
            repo, {"context_files": ["backend/AGENTS.md"]}, ["backend/old.py"]
        )


@pytest.mark.parametrize(
    "raw,prefix,expected",
    [
        ("services/a.py", "backend", "backend/services/a.py"),
        ("backend/services/a.py", "backend", "backend/services/a.py"),
        ("src/app/a.ts", "frontend", "frontend/src/app/a.ts"),
    ],
)
def test_report_path_prefixes(repo, raw, prefix, expected):
    assert verify.report_path(repo, raw, prefix) == expected


def test_cobertura_and_lcov_normalize_to_repo_paths(repo):
    xml = repo / "coverage.xml"
    xml.write_text(
        '<coverage><sources><source>/old/path</source></sources><packages><package><classes><class filename="code.py"><lines><line number="1" hits="1"/></lines></class></classes></package></packages></coverage>'
    )
    lcov = repo / "lcov.info"
    lcov.write_text("SF:src/app/service.ts\nDA:1,1\nend_of_record\n")
    paths = verify.normalize_report(
        repo,
        {"path": "coverage.xml", "format": "cobertura", "path_prefix": "backend"},
        repo / "normalized.xml",
    )
    paths |= verify.normalize_report(
        repo,
        {"path": "lcov.info", "format": "lcov", "path_prefix": "frontend"},
        repo / "normalized.info",
    )
    assert paths == {"backend/code.py", "frontend/src/app/service.ts"}
    assert 'filename="backend/code.py"' in (repo / "normalized.xml").read_text()
    assert (
        'filename="frontend/src/app/service.ts"'
        in (repo / "normalized.info").read_text()
    )
    assert 'number="1" hits="1"' in (repo / "normalized.info").read_text()


def test_missing_report_and_unmeasured_file_fail(repo):
    cfg = lib.config(repo)
    with pytest.raises(lib.Error, match="Missing fresh coverage"):
        verify.coverage_check(repo, cfg, ["backend/code.py"], "HEAD", repo)
    cfg["coverage_reports"] = []
    with pytest.raises(lib.Error, match="absent from coverage"):
        verify.coverage_check(repo, cfg, ["backend/code.py"], "HEAD", repo)


def test_backend_targets_and_missing_frontend_spec_fallback(repo):
    assert verify.test_targets(repo, "backend", ["backend/code.py"]) == ["tests.py"]
    assert verify.test_targets(repo, "frontend", ["frontend/src/app/new.ts"]) == []


def test_command_expansion_uses_argv_and_full_has_no_target_filters(repo):
    command = {
        "area": "backend",
        "cwd": "backend",
        "when": ["backend/*"],
        "argv": ["pytest", "{test_dirs}", "{changed_files}"],
    }
    argv, _, _ = verify.expand_command(
        repo, command, ["backend/code.py"], "HEAD", False
    )
    assert argv == ["pytest", "tests.py", "code.py"]
    assert verify.expand_command(repo, command, ["backend/code.py"], "HEAD", True)[
        0
    ] == ["pytest", "code.py"]


def test_lanes_overlap_and_blocking_failure_skips_only_own_lane(repo):
    commands = [
        {
            "name": "backend_ready",
            "when": ["backend/*"],
            "argv": [
                sys.executable,
                "-c",
                "import time; time.sleep(0.3); raise SystemExit(1)",
            ],
            "blocks_area": True,
        },
        {
            "name": "backend_skipped",
            "when": ["backend/*"],
            "argv": [sys.executable, "-c", "raise RuntimeError('must not run')"],
        },
        {
            "name": "frontend_ok",
            "when": ["frontend/*"],
            "argv": [sys.executable, "-c", "import time; time.sleep(0.3)"],
        },
    ]
    results = verify.lanes_run(
        repo,
        {"commands": commands},
        ["backend/code.py", "frontend/src/a.ts"],
        "HEAD",
        False,
        repo,
    )
    a, skipped, b = results
    assert skipped["status"] == "skipped"
    assert a["status"] == "failed" and b["status"] == "passed"
    assert max(a["started"], b["started"]) < min(a["finished"], b["finished"])


def test_lane_commands_run_in_order(repo):
    commands = [
        {"name": name, "when": ["backend/*"], "argv": [sys.executable, "-c", "pass"]}
        for name in ["one", "two"]
    ]
    a, b = verify.lanes_run(
        repo, {"commands": commands}, ["backend/code.py"], "HEAD", False, repo
    )
    assert a["finished"] <= b["started"]


def test_known_failures_are_exact_unexpired_and_not_errors(repo):
    report = repo / "junit.xml"
    report.write_text(
        '<testsuites><testsuite errors="0"><testcase classname="app.Test" name="test_behavior"><failure>expected</failure></testcase></testsuite></testsuites>'
    )
    cfg = {
        "known_failures": [
            {
                "test": "app.Test::test_behavior",
                "reason": "Tracked defect",
                "expires": "2999-01-01",
            }
        ]
    }
    command = {"junit": "junit.xml"}
    assert len(verify.known_failure(repo, command, {"exit_code": 1}, cfg)) == 1
    cfg["known_failures"][0]["expires"] = "2000-01-01"
    assert verify.known_failure(repo, command, {"exit_code": 1}, cfg) == []
    cfg["known_failures"][0]["expires"] = "2999-01-01"
    report.write_text(
        report.read_text()
        .replace("<failure>", "<error>")
        .replace("</failure>", "</error>")
    )
    assert verify.known_failure(repo, command, {"exit_code": 1}, cfg) == []


def test_cache_distinguishes_full_targeted_config_and_expiration():
    cached = {
        "status": "passed",
        "fingerprint": {"sha256": "a"},
        "config_hash": "b",
        "approvals": {"plan": "p"},
        "full": False,
        "commands": [],
    }
    assert verify.cache_valid(cached, {"sha256": "a"}, "b", {"plan": "p"}, False)
    assert not verify.cache_valid(cached, {"sha256": "a"}, "b", {"plan": "p"}, True)
    assert not verify.cache_valid(
        cached, {"sha256": "a"}, "changed", {"plan": "p"}, False
    )
    assert not verify.cache_valid(cached, {"sha256": "a"}, "b", {"plan": "new"}, False)
    cached["commands"] = [{"known_failures": [{"expires": "2000-01-01"}]}]
    assert not verify.cache_valid(cached, {"sha256": "a"}, "b", {"plan": "p"}, False)


def test_verify_removes_stale_reports_and_refuses_missing_fresh_coverage(
    repo, monkeypatch
):
    execute(repo)
    cfg = lib.config(repo)
    cfg["commands"] = []
    lib.write(repo / ".aidlc/config.json", cfg)
    report = repo / cfg["coverage_reports"][0]["path"]
    report.parent.mkdir(parents=True)
    report.write_text("old report")
    monkeypatch.setattr(verify, "changed_files", lambda *a: ["backend/code.py"])
    monkeypatch.setattr(
        verify, "fingerprint", lambda *a: {"merge_base": "HEAD", "sha256": "x"}
    )
    result = verify.verify(repo)
    assert result["status"] == "failed"
    assert "Missing fresh coverage" in result["error"]
    assert not report.exists()


def test_verify_cache_still_rechecks_scope(repo, monkeypatch):
    execute(repo)
    cfg = lib.config(repo)
    cfg.update(commands=[], coverage_reports=[], coverage_extensions=[])
    lib.write(repo / ".aidlc/config.json", cfg)
    monkeypatch.setattr(verify, "changed_files", lambda *a: ["backend/code.py"])
    monkeypatch.setattr(
        verify, "fingerprint", lambda *a: {"merge_base": "HEAD", "sha256": "x"}
    )
    assert verify.verify(repo)["status"] == "passed"
    assert verify.verify(repo)["reused"] is True
    monkeypatch.setattr(verify, "changed_files", lambda *a: ["outside.py"])
    result = verify.verify(repo)
    assert result["status"] == "failed"
    assert "outside approved" in result["error"]


def test_verification_cannot_pass_if_diff_changes_mid_run(repo, monkeypatch):
    execute(repo)
    cfg = lib.config(repo)
    cfg.update(commands=[], coverage_reports=[], coverage_extensions=[])
    lib.write(repo / ".aidlc/config.json", cfg)
    monkeypatch.setattr(verify, "changed_files", lambda *a: ["backend/code.py"])
    values = iter(
        [
            {"merge_base": "HEAD", "sha256": "before"},
            {"merge_base": "HEAD", "sha256": "after"},
        ]
    )
    monkeypatch.setattr(verify, "fingerprint", lambda *a: next(values))
    result = verify.verify(repo)
    assert result["status"] == "failed" and "changed during" in result["error"]


def test_formatter_never_touches_unplanned_or_protected_files(repo, monkeypatch):
    execute(repo)
    (repo / "backend/other.py").write_text("x=1\n")
    calls = []
    monkeypatch.setattr(
        format_hook.subprocess,
        "run",
        lambda argv, **kw: (
            calls.append(argv) or subprocess.CompletedProcess(argv, 0, "", "")
        ),
    )
    format_hook.format_files(
        repo,
        ["backend/code.py", "backend/other.py", ".aidlc/bin/lib.py"],
        lib.load_state(repo),
    )
    assert len(calls) == 2
    assert all(c[-1] == "backend/code.py" for c in calls)


def test_shell_formatting_only_selects_files_edited_by_that_call(repo):
    payload = {"tool_name": "Bash", "tool_use_id": "format-test"}
    format_hook.before_shell(repo, payload)
    (repo / "backend/code.py").write_text("changed=2\n")
    assert format_hook.edited_paths(repo, payload) == ["backend/code.py"]
    assert format_hook.edited_paths(repo, payload) == []


def test_formatter_failure_is_nonblocking(repo):
    result = subprocess.run(
        [sys.executable, str(Path(format_hook.__file__))],
        cwd=repo,
        input="{}",
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0
    assert "formatting skipped" in result.stdout


def test_guard_allows_verify_only_after_plan_approval(repo):
    execute(repo)
    tool(repo, "python .aidlc/bin/verify.py")
    tool(repo, "python .aidlc/bin/verify.py --full")
    with pytest.raises(lib.Error):
        tool(repo, "python .aidlc/bin/verify.py --approve")


def test_lcov_conversion_preserves_uncovered_lines(repo):
    source = repo / "lcov.info"
    source.write_text("SF:src/a.ts\nDA:1,0\nDA:2,3\nend_of_record\n")
    target = repo / "normalized.xml"
    verify.normalize_report(
        repo, {"path": "lcov.info", "format": "lcov", "path_prefix": "frontend"}, target
    )
    document = verify.ET.parse(target)
    assert [
        (line.get("number"), line.get("hits")) for line in document.findall(".//line")
    ] == [("1", "0"), ("2", "3")]


def test_coverage_rejects_report_path_escape(repo):
    with pytest.raises(lib.Error):
        verify.report_path(repo, "../../outside.py", "backend")
    with pytest.raises(lib.Error):
        verify.report_path(repo, "/outside.py", "backend")


def test_full_mode_adds_build_and_removes_target_filters(repo):
    cfg = lib.config(repo)
    build = next(c for c in cfg["commands"] if c["name"] == "frontend_build")
    assert build["full_only"] is True
    assert all(
        "backend/*" in c["when"] for c in cfg["commands"] if c["area"] == "backend"
    )


def test_verify_rejects_unapproved_plan(repo):
    from test_gates import start

    start(repo)
    with pytest.raises(lib.Error, match="approved"):
        verify.verify(repo)
