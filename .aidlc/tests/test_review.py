"""Review/delivery invariants; external mutations mocked in disposable repositories."""

import copy
import json
import subprocess
from pathlib import Path
from unittest.mock import Mock

import deliver
import evidence
import lib
import pr_body
import pytest
import review
from test_gates import execute, prompt, tool
from test_gates import repo as repo_fixture

repo = repo_fixture


def evidence_fixture(root, full=True, findings=None):
    execute(root)
    state = lib.load_state(root)
    bound = evidence.binding(root, state)
    directory = lib.feature_dir(root, state["id"])
    verification = {
        **bound,
        "status": "passed",
        "at": lib.now(),
        "full": full,
        "commands": [],
        "changed_files": ["backend/code.py"],
        "coverage": {"status": "passed"},
    }
    lib.write(directory / "verify.json", verification)
    findings = findings or []
    result = {
        **bound,
        "status": "open" if findings else "clean",
        "round": 1,
        "at": lib.now(),
        "findings": findings,
        "reviewers": [
            {
                "name": "general",
                "summary": "Test fixture only",
                "findings": findings,
                "dispositions": [],
            }
        ],
    }
    lib.write(directory / "review.json", result)
    return state, directory


def finding():
    return {
        "id": "F1",
        "severity": "should-fix",
        "title": "Wrong value",
        "path": "backend/code.py",
        "line": 1,
        "rule": "AC1",
        "evidence": "value = 1",
        "scenario": "Caller expects 2 but gets 1",
        "pre_existing": False,
        "also_at": [],
    }


@pytest.mark.parametrize(
    "change", ["code", "config", "plan", "verify-failed", "targeted", "review-stale"]
)
def test_delivery_rejects_invalid_evidence_even_with_override(repo, change):
    _, directory = evidence_fixture(repo)
    if change == "code":
        (repo / "backend/code.py").write_text("value = 2\n")
    elif change == "config":
        cfg = lib.config(repo)
        cfg["coverage_threshold"] = 99
        lib.write(repo / ".aidlc/config.json", cfg)
    elif change == "plan":
        with (directory / "plan.md").open("a") as f:
            f.write("\nAmended\n")
    elif change in ("verify-failed", "targeted"):
        data = lib.read(directory / "verify.json")
        data.update(
            {"status": "failed"} if change == "verify-failed" else {"full": False}
        )
        lib.write(directory / "verify.json", data)
    else:
        data = lib.read(directory / "review.json")
        data["fingerprint"]["sha256"] = "old"
        lib.write(directory / "review.json", data)
    with pytest.raises(lib.Error):
        prompt(repo, "APPROVE DELIVERY sample WITH OPEN FINDINGS")
    assert "delivery" not in lib.load_state(repo)["approvals"]


def test_human_delivery_override_is_recorded_and_not_implicit(repo):
    f = {**finding(), "reviewer": "general"}
    _, directory = evidence_fixture(repo, findings=[f])
    with pytest.raises(lib.Error, match="Resolve review"):
        prompt(repo, "APPROVE DELIVERY sample")
    prompt(repo, "APPROVE DELIVERY sample WITH OPEN FINDINGS")
    approval = lib.load_state(repo)["approvals"]["delivery"]
    assert approval["override"] and approval["open_findings"] == [f]
    assert approval["review_hash"] == lib.doc_hash(directory / "review.json")


def test_targeted_evidence_can_generate_honest_preview_but_not_delivery(repo):
    state, directory = evidence_fixture(repo, full=False)
    title, body = pr_body.generate(repo, state)
    assert title == "Implement the approved behavior" and "mode: targeted" in body
    assert "awaiting human approval" in body and "Planned tests / waiver" in body
    assert "<details>" in body and "human-prompt:codex:test-session" in body
    assert (directory / "pr-body.md").read_text() == body
    assert pr_body.generate(repo, state) == (title, body)
    with pytest.raises(lib.Error):
        prompt(repo, "APPROVE DELIVERY sample")


@pytest.mark.parametrize(
    "defect",
    [
        "no-rule",
        "no-scenario",
        "line-zero",
        "bad-severity",
        "four-nits",
        "missing-prior",
        "false-resolution",
    ],
)
def test_invalid_review_cannot_be_clean(defect):
    f = finding()
    data = {"summary": "review", "findings": [f], "dispositions": []}
    prior = []
    if defect == "no-rule":
        f["rule"] = ""
    if defect == "no-scenario":
        f["scenario"] = ""
    if defect == "line-zero":
        f["line"] = 0
    if defect == "bad-severity":
        f["severity"] = "info"
    if defect == "four-nits":
        data["findings"] = [{**f, "severity": "nit", "id": str(i)} for i in range(4)]
    if defect == "missing-prior":
        prior = [f]
    if defect == "false-resolution":
        prior = [f]
        data["dispositions"] = [{"id": "F1", "status": "resolved", "reason": "fixed"}]
    with pytest.raises(lib.Error):
        review.validate(data, prior)


def test_nits_and_preexisting_never_block():
    data = {
        "findings": [
            {**finding(), "severity": "nit"},
            {**finding(), "pre_existing": True},
        ]
    }
    assert review.open_findings(data) == []


def test_round_limit_extension_and_dispositions(repo, monkeypatch):
    _, directory = evidence_fixture(repo)
    data = lib.read(directory / "review.json")
    data["round"] = 4
    lib.write(directory / "review.json", data)
    runner = Mock(
        return_value={
            "name": "general",
            "summary": "clean",
            "findings": [],
            "dispositions": [],
        }
    )
    monkeypatch.setattr(review, "run_reviewer", runner)
    assert review.review(repo)[0] == 3
    runner.assert_not_called()
    prompt(repo, "EXTEND REVIEW sample")
    assert review.review(repo)[0] == 0
    assert lib.read(directory / "review.json")["round"] == 5
    assert (directory / "reviews/round-5.md").exists()


def test_review_detects_concurrent_edit(repo, monkeypatch):
    _, directory = evidence_fixture(repo)
    before = (directory / "review.json").read_bytes()

    def run(*args):
        (repo / "backend/code.py").write_text("value = 999\n")
        return {
            "name": "general",
            "summary": "clean",
            "findings": [],
            "dispositions": [],
        }

    monkeypatch.setattr(review, "run_reviewer", run)
    with pytest.raises(lib.Error, match="changed during review"):
        review.review(repo)
    assert (directory / "review.json").read_bytes() == before


def test_reviewer_uses_fresh_readonly_snapshot_and_schema(repo, monkeypatch):
    state, directory = evidence_fixture(repo)
    (directory / "reviews").mkdir()
    (repo / ".codex").mkdir()
    (repo / ".codex/hooks.json").write_text("{}")
    (repo / ".env").write_text("DO NOT COPY")

    def run(argv, **kwargs):
        assert "writing_policy" in kwargs["input"]
        assert "Google Technical Writing One" in kwargs["input"]
        workspace = Path(kwargs["cwd"])
        assert "--sandbox" in argv and argv[argv.index("--sandbox") + 1] == "read-only"
        assert (
            "--ignore-user-config" in argv
            and "--ephemeral" in argv
            and "resume" not in argv
        )
        assert (
            not (workspace / ".codex").exists() and not (workspace / ".aidlc").exists()
        )
        assert (
            not (workspace / ".env").exists()
            and (workspace / "backend/code.py").exists()
        )
        output = Path(argv[argv.index("--output-last-message") + 1])
        output.write_text(
            json.dumps({"summary": "clean", "findings": [], "dispositions": []})
        )
        return subprocess.CompletedProcess(argv, 0, "", "")

    # Added files change fingerprint; this unit isolates the runner contract.
    monkeypatch.setattr(review.subprocess, "run", run)
    monkeypatch.setattr(
        review,
        "snapshot",
        lambda root, dest, base: (
            (dest / "backend").mkdir(),
            (dest / "backend/code.py").write_text("value=1\n"),
            "",
        )[-1],
    )
    cfg = lib.config(repo)["review"]["reviewers"][0]
    bound = lib.read(directory / "verify.json")
    assert (
        review.run_reviewer(repo, directory, cfg, 1, bound, bound, [])["findings"] == []
    )


def test_snapshot_excludes_secret_and_hook_files(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    lib.git(repo, "init", "--quiet")
    lib.write(repo / ".aidlc/config.json", {"secret_globs": ["private-vars*"]})
    excluded = [
        ".env",
        "backend/.env.example",
        "frontend/test.env",
        "landing/test.env.local",
        "nested/.secrets/settings.txt",
        "sample.key",
        "sample.p12",
        "sample.pem",
        "sample.pfx",
        "nested/credentials.json",
        "nested/secrets.json",
        "nested/service-account-test.json",
        ".codex/hooks.json",
    ]
    sample = repo / "dummy.txt"
    sample.write_text("synthetic excluded file\n")
    blob = lib.git(repo, "hash-object", "-w", sample.name)
    for name in excluded:
        lib.git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},{name}")
    sample.unlink()

    source = repo / "sample.py"
    source.write_text("value = 1\n")
    deleted = repo / "deleted.py"
    deleted.write_text("value = 0\n")
    lib.git(repo, "add", "--", source.name, deleted.name)
    lib.git(
        repo,
        "-c",
        "user.name=AIDLC Test",
        "-c",
        "user.email=aidlc@example.test",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "--quiet",
        "-m",
        "Synthetic baseline",
    )
    base = lib.git(repo, "rev-parse", "HEAD")
    source.write_text("value = 2\n")
    deleted.unlink()
    (repo / "safe-untracked.md").write_text("review this\n")
    (repo / "private-vars.example").write_text("synthetic excluded file\n")
    dest = tmp_path / "snapshot"
    dest.mkdir()

    diff = review.snapshot(repo, dest, base)
    assert "+value = 2" in diff
    assert "-value = 0" in diff
    assert "synthetic excluded file" not in diff
    assert sorted(path.name for path in dest.iterdir()) == [
        "safe-untracked.md",
        "sample.py",
    ]
    for name in [*excluded, "private-vars.example"]:
        with pytest.raises(lib.Error, match="Finding evidence must name a safe file"):
            review.validate_location(repo, dest, base, name, 1)
    review.validate_location(repo, dest, base, deleted.name, 1)


def test_trusted_entrypoints_allowed_but_raw_agents_and_gh_denied(repo):
    execute(repo)
    for script in ["review.py", "pr_body.py", "deliver.py draft", "deliver.py ready"]:
        tool(repo, f"python .aidlc/bin/{script}")
    for command in [
        "codex exec hi",
        "gh pr ready",
        "git push origin master",
        "python .aidlc/bin/review.py --sandbox danger-full-access",
    ]:
        with pytest.raises(lib.Error):
            tool(repo, command)


def test_delivery_marks_done_only_after_remote_confirmation(repo, monkeypatch):
    state, _ = evidence_fixture(repo)
    prompt(repo, "APPROVE DELIVERY sample")
    bound = evidence.binding(repo, state)
    monkeypatch.setattr(deliver, "checks", lambda *a, **k: bound)
    info = {"number": 1, "url": "https://example.test/pr/1", "isDraft": True}
    monkeypatch.setattr(deliver, "pr_info", lambda *a: copy.deepcopy(info))

    def gh(*args):
        if "ready" in args:
            info["isDraft"] = False
        return ""

    monkeypatch.setattr(deliver, "gh", gh)
    assert deliver.deliver(repo, "ready")["isDraft"] is False
    assert (
        lib.active(repo) is None and lib.load_state(repo, "sample")["phase"] == "DONE"
    )


def test_failed_ready_leaves_feature_active(repo, monkeypatch):
    state, _ = evidence_fixture(repo)
    prompt(repo, "APPROVE DELIVERY sample")
    monkeypatch.setattr(
        deliver, "checks", lambda *a, **k: evidence.binding(repo, state)
    )
    monkeypatch.setattr(deliver, "pr_info", lambda *a: {"number": 1, "isDraft": True})

    def fail(*args):
        raise lib.Error("remote failed")

    monkeypatch.setattr(deliver, "gh", fail)
    with pytest.raises(lib.Error, match="remote failed"):
        deliver.deliver(repo, "ready")
    assert lib.active(repo) == "sample" and lib.load_state(repo)["phase"] == "EXECUTE"


def test_new_review_invalidates_delivery_approval(repo):
    state, directory = evidence_fixture(repo)
    prompt(repo, "APPROVE DELIVERY sample")
    data = lib.read(directory / "review.json")
    data["round"] += 1
    lib.write(directory / "review.json", data)
    with pytest.raises(lib.Error, match="missing or stale"):
        deliver.checks(repo, lib.load_state(repo), ready=True)


def test_multiple_reviewers_run_concurrently_and_open_findings_block(repo, monkeypatch):
    import threading

    state, directory = evidence_fixture(repo)
    cfg = lib.config(repo)
    cfg["review"]["reviewers"].append(
        {**cfg["review"]["reviewers"][0], "name": "tests"}
    )
    lib.write(repo / ".aidlc/config.json", cfg)
    bound = evidence.binding(repo, state)
    v = lib.read(directory / "verify.json")
    v.update(bound)
    lib.write(directory / "verify.json", v)
    barrier = threading.Barrier(2)

    def run(root, directory, reviewer, *args):
        barrier.wait(timeout=5)
        return {
            "name": reviewer["name"],
            "summary": "checked",
            "findings": [finding()] if reviewer["name"] == "tests" else [],
            "dispositions": [],
        }

    monkeypatch.setattr(review, "run_reviewer", run)
    code, result = review.review(repo)
    assert code == 1 and result["status"] == "open"
    assert len(result["reviewers"]) == 2


def test_prior_finding_resolution_and_rebuttal_contract():
    f = finding()
    clean = {
        "summary": "Rebuttal verified",
        "findings": [],
        "dispositions": [
            {
                "id": "F1",
                "status": "withdrawn",
                "reason": "Documented integer contract excludes that input",
            }
        ],
    }
    assert review.validate(clean, [f]) == clean
    retained = {
        "summary": "Not fixed",
        "findings": [f],
        "dispositions": [
            {"id": "F1", "status": "still-open", "reason": "Same failure remains"}
        ],
    }
    assert review.validate(retained, [f]) == retained


def test_delivery_without_evidence_never_contacts_github(repo, monkeypatch):
    execute(repo)
    remote = Mock()
    monkeypatch.setattr(deliver, "gh", remote)
    for action in ("draft", "ready"):
        with pytest.raises(lib.Error):
            deliver.deliver(repo, action)
    remote.assert_not_called()


def test_reviewer_failure_preserves_previous_round(repo, monkeypatch):
    _, directory = evidence_fixture(repo)
    before = (directory / "review.json").read_bytes()

    def fail(*args):
        raise lib.Error("reviewer unavailable")

    monkeypatch.setattr(review, "run_reviewer", fail)
    with pytest.raises(lib.Error, match="unavailable"):
        review.review(repo)
    assert (directory / "review.json").read_bytes() == before


def test_delivery_requires_feature_branch_and_clean_tree(repo, monkeypatch):
    state, _ = evidence_fixture(repo)
    with pytest.raises(lib.Error, match="feature branch"):
        deliver.checks(repo, state)
    real_git = deliver.git

    def branch_only(root, *args):
        return (
            state["branch"]
            if args == ("branch", "--show-current")
            else real_git(root, *args)
        )

    monkeypatch.setattr(deliver, "git", branch_only)
    with pytest.raises(lib.Error, match="working tree must be clean"):
        deliver.checks(repo, state)


def test_wrong_remote_head_cannot_be_marked_ready(repo, monkeypatch):
    state, _ = evidence_fixture(repo)
    remote = {
        "headRefName": state["branch"],
        "headRefOid": "wrong",
        "baseRefName": state["base_branch"],
        "state": "OPEN",
    }
    monkeypatch.setattr(deliver, "gh", lambda *a: json.dumps(remote))
    with pytest.raises(lib.Error, match="match the approved branch"):
        deliver.pr_info(repo, state)


@pytest.mark.parametrize("base", ["develop", "master"])
def test_delivery_requires_develop_pr_target(repo, monkeypatch, base):
    state, _ = evidence_fixture(repo)
    state["base_branch"] = "develop"
    remote = {
        "headRefName": state["branch"],
        "headRefOid": lib.git(repo, "rev-parse", "HEAD"),
        "baseRefName": base,
        "state": "OPEN",
    }
    monkeypatch.setattr(deliver, "gh", lambda *a: json.dumps(remote))
    if base == "develop":
        assert deliver.pr_info(repo, state) == remote
    else:
        with pytest.raises(lib.Error, match="match the approved branch"):
            deliver.pr_info(repo, state)


def test_edit_after_delivery_approval_revokes_it(repo):
    _, _ = evidence_fixture(repo)
    prompt(repo, "APPROVE DELIVERY sample")
    assert "delivery" in lib.load_state(repo)["approvals"]
    (repo / "backend/code.py").write_text("value = 2\n")
    with lib.locked(repo):
        state = lib.sync(repo, lib.load_state(repo))
    assert "delivery" not in state["approvals"]


def test_deleted_file_findings_can_cite_merge_base(repo, tmp_path):
    snapshot = tmp_path / "review-snapshot"
    snapshot.mkdir()
    base = lib.git(repo, "rev-parse", "HEAD")
    # Fixture has Git metadata but no copy of this tracked source file.
    review.validate_location(
        repo, snapshot, base, "backend/apps/orders/serializers.py", 1
    )
    with pytest.raises(lib.Error):
        review.validate_location(
            repo, snapshot, base, "backend/apps/orders/serializers.py", 100000
        )
