"""Behavioral tests in disposable repositories; never approve a live feature."""

import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2]
BIN = SOURCE / ".aidlc/bin"
sys.path.insert(0, str(BIN))
import approve_hook  # noqa: E402
import gate  # noqa: E402
import guard  # noqa: E402
import lib  # noqa: E402 - scripts intentionally live outside a Python package


@pytest.fixture
def repo(tmp_path):
    # Copy existing Git metadata; create only disposable local refs when needed.
    root = tmp_path / "repo"
    root.mkdir()
    shutil.copytree(SOURCE / ".git", root / ".git")
    shutil.copytree(
        SOURCE / ".aidlc",
        root / ".aidlc",
        ignore=shutil.ignore_patterns("work", "__pycache__"),
    )
    cfg = lib.config(root)
    cfg.update(delivery_enabled=True, commits_enabled=True)
    lib.write(root / ".aidlc/config.json", cfg)
    base = cfg["base_branch"]
    if not lib.git(root, "branch", "--list", base):
        lib.git(root, "branch", base, "HEAD")
    (root / "backend").mkdir()
    (root / "backend/code.py").write_text("value = 1\n")
    (root / "backend/tests.py").write_text("def test_value(): pass\n")
    return root


def event(repo, kind, **kwargs):
    return {
        "hook_event_name": kind,
        "session_id": "codex:test-session",
        "turn_id": "codex:test-turn",
        "cwd": str(repo),
        **kwargs,
    }


def prompt(repo, text, **kwargs):
    payload = event(repo, "UserPromptSubmit", prompt=text, **kwargs)
    with lib.locked(repo):
        approve_hook.handle(repo, payload)


def tool(repo, command, kind="Bash", **kwargs):
    payload = event(
        repo, "PreToolUse", tool_name=kind, tool_input={"command": command}, **kwargs
    )
    with lib.locked(repo):
        guard.handle(repo, payload)


def start(repo):
    prompt(repo, "Please add the feature")
    tool(repo, 'python .aidlc/bin/gate.py start "Add a feature" --id sample')
    with lib.locked(repo):
        return gate.start(
            repo,
            "Add a feature",
            "sample",
            ["start", "Add a feature", "--id", "sample"],
        )


def fill_intent(repo):
    path = repo / ".aidlc/work/sample/intent.md"
    text = path.read_text().replace("[TODO]", "specified behavior")
    text = text.replace(
        "[OPEN] State each question with a recommended answer; resolve before approval.",
        "None.",
    )
    path.write_text(text)


def plan_data():
    return {
        "pr": {
            "title": "Implement the approved behavior",
            "changes": "Implement the behavior and verify the public API contract.",
            "usage": [],
            "usage_omission_reason": "Internal fixture with no user-facing workflow.",
            "limitations": [],
            "diagram": None,
        },
        "steps": [
            {
                "id": "S1",
                "title": "Implement behavior",
                "files": ["backend/code.py", "backend/tests.py"],
            }
        ],
        "files": [
            {"path": "backend/code.py", "serves": ["AC1"]},
            {"path": "backend/tests.py", "serves": ["AC1"]},
        ],
        "tests": [
            {
                "path": "backend/tests.py",
                "new": False,
                "why_new_file": "",
                "cases": [
                    {
                        "name": "expected behavior",
                        "covers": ["AC1"],
                        "seam": "public API",
                    }
                ],
            }
        ],
        "waivers": [],
    }


def fill_plan(repo, data=None):
    data = data if data is not None else plan_data()
    text = "# Plan\n\n" + "".join(
        f"## {title}\nDocumented.\n\n"
        for title in [
            "Approach",
            "Steps",
            "Test strategy",
            "Rollout",
            "Plan amendments",
        ]
    )
    text += "```json aidlc-plan\n" + json.dumps(data) + "\n```\n"
    (repo / ".aidlc/work/sample/plan.md").write_text(text)


def execute(repo):
    start(repo)
    fill_intent(repo)
    prompt(repo, "APPROVE INTENT sample")
    fill_plan(repo)
    prompt(repo, "APPROVE PLAN sample")


def patch(*paths):
    return (
        "*** Begin Patch\n"
        + "".join(f"*** Update File: {p}\n@@\n-a\n+b\n" for p in paths)
        + "*** End Patch\n"
    )


def test_start_requires_live_hooks(repo):
    with pytest.raises(lib.Error, match="Hooks not proven"):
        gate.start(
            repo,
            "Add a feature",
            "sample",
            ["start", "Add a feature", "--id", "sample"],
        )


def test_receipt_is_exact_and_single_use(repo):
    prompt(repo, "Start")
    tool(repo, 'python .aidlc/bin/gate.py start "Add a feature" --id sample')
    with pytest.raises(lib.Error, match="exact"):
        gate.start(repo, "Other", "other", ["start", "Other", "--id", "other"])
    gate.start(
        repo, "Add a feature", "sample", ["start", "Add a feature", "--id", "sample"]
    )
    with pytest.raises(lib.Error, match="exact"):
        gate.start(
            repo,
            "Add a feature",
            "sample",
            ["start", "Add a feature", "--id", "sample"],
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("at", "2000-01-01T00:00:00+00:00"),
        ("session_id", "other"),
        ("turn_id", "other"),
    ],
)
def test_stale_or_other_turn_receipts_fail(repo, field, value):
    start(repo)
    path = repo / ".aidlc/work/.hooks-seen.json"
    seen = lib.read(path)
    seen["PreToolUse"].update({"consumed": False, field: value})
    lib.write(path, seen)
    with pytest.raises(lib.Error):
        gate.start(
            repo,
            "Add a feature",
            "sample",
            ["start", "Add a feature", "--id", "sample"],
        )


def test_phase_transitions_and_bound_approvals(repo):
    execute(repo)
    state = lib.load_state(repo)
    assert state["phase"] == "EXECUTE"
    for name in ["intent", "plan"]:
        assert state["approvals"][name]["sha256"] == lib.doc_hash(
            repo / f".aidlc/work/sample/{name}.md"
        )
        assert state["approvals"][name]["by"] == "human-prompt:codex:test-session"
    tool(repo, patch("backend/code.py", "backend/tests.py"), "apply_patch")


@pytest.mark.parametrize(
    "text",
    [
        "APPROVE INTENT sample\n",
        " APPROVE INTENT sample",
        "Please APPROVE INTENT sample",
        "APPROVE INTENT sample\nDo more",
        "approve intent sample",
    ],
)
def test_approval_requires_entire_exact_prompt(repo, text):
    start(repo)
    fill_intent(repo)
    prompt(repo, text)
    assert not lib.load_state(repo)["approvals"]


@pytest.mark.parametrize("marker", ["agent_id", "agent_type"])
def test_subagents_cannot_approve_or_attest(repo, marker):
    start(repo)
    fill_intent(repo)
    before = lib.read(repo / ".aidlc/work/.hooks-seen.json")
    prompt(repo, "APPROVE INTENT sample", **{marker: "child"})
    assert not lib.load_state(repo)["approvals"]
    assert lib.read(repo / ".aidlc/work/.hooks-seen.json") == before


def test_wrong_feature_and_unresolved_intent_block(repo):
    start(repo)
    with pytest.raises(lib.Error, match="active"):
        prompt(repo, "APPROVE INTENT other")
    with pytest.raises(lib.Error, match="placeholders"):
        prompt(repo, "APPROVE INTENT sample")
    with pytest.raises(lib.Error, match="intent"):
        prompt(repo, "APPROVE PLAN sample")


@pytest.mark.parametrize("name,phase", [("intent", "INTENT"), ("plan", "PLAN")])
def test_editing_approved_document_revokes_code_access(repo, name, phase):
    execute(repo)
    path = repo / f".aidlc/work/sample/{name}.md"
    path.write_text(path.read_text() + "\nAmendment.\n")
    with pytest.raises(lib.Error, match="not allowed"):
        tool(repo, patch("backend/code.py"), "apply_patch")
    state = lib.load_state(repo)
    assert state["phase"] == phase
    assert "plan" not in state["approvals"]
    if name == "intent":
        assert not state["approvals"]


def test_plan_reapproval_restores_access(repo):
    execute(repo)
    path = repo / ".aidlc/work/sample/plan.md"
    path.write_text(path.read_text() + "\nDocumented amendment.\n")
    prompt(repo, "APPROVE PLAN sample")
    tool(repo, patch("backend/code.py"), "apply_patch")


@pytest.mark.parametrize("phase", ["INTENT", "PLAN"])
def test_code_is_readonly_before_execute(repo, phase):
    start(repo)
    if phase == "PLAN":
        fill_intent(repo)
        prompt(repo, "APPROVE INTENT sample")
    tool(repo, patch(".aidlc/work/sample/progress.md"), "apply_patch")
    with pytest.raises(lib.Error):
        tool(repo, patch("backend/code.py"), "apply_patch")
    with pytest.raises(lib.Error):
        tool(repo, 'git commit -m "not yet"')


@pytest.mark.parametrize(
    "path",
    [
        "backend/other.py",
        ".aidlc/config.json",
        ".aidlc/bin/lib.py",
        ".aidlc/work/sample/state.json",
        ".aidlc/work/sample/reviews/round-1.md",
        ".codex/hooks.json",
        ".agents/skills/aidlc/SKILL.md",
        "../escape.py",
    ],
)
def test_every_patch_path_is_checked(repo, path):
    execute(repo)
    with pytest.raises(lib.Error):
        tool(repo, patch("backend/code.py", path), "apply_patch")


def test_patch_rename_destination_is_checked(repo):
    execute(repo)
    with pytest.raises(lib.Error):
        tool(
            repo,
            "*** Begin Patch\n*** Update File: backend/code.py\n*** Move to: backend/unplanned.py\n@@\n-a\n+b\n*** End Patch\n",
            "apply_patch",
        )


def test_symlink_is_not_a_scope_escape(repo, tmp_path):
    execute(repo)
    (repo / "backend/code.py").unlink()
    (repo / "backend/code.py").symlink_to(tmp_path / "outside.py")
    with pytest.raises(lib.Error, match="Symlink"):
        tool(repo, patch("backend/code.py"), "apply_patch")


@pytest.mark.parametrize(
    "path", [".env", "backend/.env.test", "private.pem", "private.key", "id_rsa.pub"]
)
@pytest.mark.parametrize("running", [True, False])
def test_secret_reads_and_patches_always_block(repo, path, running):
    if running:
        execute(repo)
    with pytest.raises(lib.Error):
        tool(repo, f"cat {path}")
    with pytest.raises(lib.Error):
        tool(repo, patch(path), "apply_patch")


def test_example_files_and_inactive_maintenance_allowed(repo):
    tool(repo, "cat backend/.env.example")
    tool(repo, patch(".aidlc/bin/lib.py"), "apply_patch")


def test_recursive_search_does_not_open_secrets(repo):
    (repo / "backend/.env").touch()
    with pytest.raises(lib.Error, match="secrets"):
        tool(repo, "rg pattern backend")


@pytest.mark.parametrize(
    "command",
    [
        "python .aidlc/bin/approve_hook.py",
        "python -c 'print(1)'",
        "codex exec hello",
        "claude hello",
        "sh -c 'echo test'",
        "cat backend/code.py > backend/other.py",
        "git reset --hard",
        "git push",
        "gh pr create --draft",
        "gh pr ready",
        "git add .",
        "git -c core.hooksPath=/tmp commit -m test",
        "cat backend/*",
        "git show HEAD:.env",
    ],
)
def test_shell_bypasses_and_premature_delivery_block(repo, command):
    execute(repo)
    with pytest.raises(lib.Error):
        tool(repo, command)


def test_context_cannot_use_always_allowed(repo):
    execute(repo)
    path = repo / ".aidlc/config.json"
    cfg = lib.read(path)
    cfg["always_allowed"] = ["AGENTS.md"]
    lib.write(path, cfg)
    with pytest.raises(lib.Error):
        tool(repo, patch("AGENTS.md"), "apply_patch")


def test_pause_resume_and_wrong_session(repo):
    execute(repo)
    with pytest.raises(lib.Error, match="Resume"):
        payload = event(repo, "UserPromptSubmit", prompt="APPROVE PLAN sample")
        payload["session_id"] = "other"
        approve_hook.handle(repo, payload)
    prompt(repo, "AIDLC PAUSE sample")
    assert lib.active(repo) is None
    tool(repo, patch("backend/unrelated.py"), "apply_patch")
    prompt(repo, "Resume feature")
    tool(repo, "python .aidlc/bin/gate.py start sample")
    state = gate.start(repo, "sample", None, ["start", "sample"])
    assert state["phase"] == "EXECUTE"


def test_new_feature_records_configured_integration_branch(repo):
    cfg = lib.config(repo)
    cfg["base_branch"] = "integration-test"
    lib.git(repo, "branch", "integration-test", "HEAD")
    lib.write(repo / ".aidlc/config.json", cfg)
    state = start(repo)
    assert state["base_branch"] == "integration-test"


def test_resume_rejects_changed_base_without_rewriting_paused_state(repo):
    execute(repo)
    prompt(repo, "AIDLC PAUSE sample")
    state_path = repo / ".aidlc/work/sample/state.json"
    before = state_path.read_bytes()
    cfg = lib.config(repo)
    cfg["base_branch"] = "different-base"
    lib.write(repo / ".aidlc/config.json", cfg)
    prompt(repo, "Resume feature")
    tool(repo, "python .aidlc/bin/gate.py start sample")
    with pytest.raises(lib.Error, match="Feature base differs"):
        gate.start(repo, "sample", None, ["start", "sample"])
    assert state_path.read_bytes() == before
    assert lib.active(repo) is None


def test_delivery_without_evidence_blocked_and_review_extension_recorded(repo):
    execute(repo)
    for phrase in [
        "APPROVE DELIVERY sample",
        "APPROVE DELIVERY sample WITH OPEN FINDINGS",
    ]:
        with pytest.raises(lib.Error):
            prompt(repo, phrase)
    prompt(repo, "EXTEND REVIEW sample")
    assert lib.load_state(repo)["review_extensions"] == 1


@pytest.mark.parametrize(
    "defect",
    [
        "uncovered",
        "unknown-ac",
        "new-test-reason",
        "unplanned-test",
        "duplicate-file",
        "secret",
        "missing-step",
        "no-seam",
    ],
)
def test_invalid_plans_cannot_be_approved(repo, defect):
    start(repo)
    fill_intent(repo)
    prompt(repo, "APPROVE INTENT sample")
    data = plan_data()
    if defect == "uncovered":
        data["tests"] = []
    if defect == "unknown-ac":
        data["files"][0]["serves"] = ["AC99"]
    if defect == "new-test-reason":
        data["tests"][0]["new"] = True
    if defect == "unplanned-test":
        data["tests"][0]["path"] = "other.py"
    if defect == "duplicate-file":
        data["files"].append(copy.deepcopy(data["files"][0]))
    if defect == "secret":
        data["files"][0]["path"] = ".env"
    if defect == "missing-step":
        data["steps"][0]["files"] = ["backend/code.py"]
    if defect == "no-seam":
        data["tests"][0]["cases"][0]["seam"] = ""
    fill_plan(repo, data)
    with pytest.raises(lib.Error):
        prompt(repo, "APPROVE PLAN sample")


def test_explicit_test_waiver_is_bound_to_plan(repo):
    start(repo)
    fill_intent(repo)
    prompt(repo, "APPROVE INTENT sample")
    data = plan_data()
    data["tests"] = []
    data["waivers"] = [
        {"ac": "AC1", "reason": "Documentation-only acceptance criterion"}
    ]
    fill_plan(repo, data)
    prompt(repo, "APPROVE PLAN sample")
    assert lib.load_state(repo)["phase"] == "EXECUTE"


def test_cli_cannot_approve(repo):
    result = subprocess.run(
        [sys.executable, str(BIN / "gate.py"), "approve", "sample"],
        cwd=repo,
        capture_output=True,
    )
    assert result.returncode != 0
    assert b"invalid choice" in result.stderr


def test_hook_entrypoint_returns_real_deny_contract(repo):
    execute(repo)
    payload = event(
        repo,
        "PreToolUse",
        tool_name="apply_patch",
        tool_input={"command": patch("backend/unplanned.py")},
    )
    result = subprocess.run(
        [sys.executable, str(BIN / "guard.py"), "--client", "codex"],
        cwd=repo,
        input=json.dumps(
            {
                **payload,
                "session_id": payload["session_id"].removeprefix("codex:"),
                "turn_id": payload["turn_id"].removeprefix("codex:"),
            }
        ),
        text=True,
        capture_output=True,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert "AIDLC: Path not allowed in EXECUTE: backend/unplanned.py" in result.stderr


def test_fingerprint_includes_untracked_content(repo):
    before = lib.fingerprint(repo)
    (repo / "new.py").write_text("first\n")
    middle = lib.fingerprint(repo)
    (repo / "new.py").write_text("second\n")
    after = lib.fingerprint(repo)
    assert before["merge_base"] == after["merge_base"]
    assert len({before["sha256"], middle["sha256"], after["sha256"]}) == 3


def test_gate_accepts_quoted_requirement_punctuation(repo):
    prompt(repo, "Start a feature")
    args = ["start", "Admins archive; lists hide archived projects", "--id", "archive"]
    tool(
        repo,
        'python .aidlc/bin/gate.py start "Admins archive; lists hide archived projects" --id archive',
    )
    state = gate.start(repo, args[1], "archive", args)
    assert state["requirement"] == args[1]


@pytest.mark.parametrize(
    "command",
    [
        "cat $(whoami)",
        "cat `whoami`",
        "cat backend/code.py; echo bad",
        "rg --pre=python pattern backend/code.py",
    ],
)
def test_expansion_and_search_execution_block(repo, command):
    execute(repo)
    with pytest.raises(lib.Error):
        tool(repo, command)


def test_new_test_file_stays_valid_after_creation_and_amendment(repo):
    execute(repo)
    data = plan_data()
    data["files"].append({"path": "backend/new_test.py", "serves": ["AC1"]})
    data["steps"][0]["files"].append("backend/new_test.py")
    data["tests"].append(
        {
            "path": "backend/new_test.py",
            "new": True,
            "why_new_file": "New public seam",
            "cases": [
                {"name": "new seam", "covers": ["AC1"], "seam": "public service"}
            ],
        }
    )
    fill_plan(repo, data)
    prompt(repo, "APPROVE PLAN sample")
    (repo / "backend/new_test.py").write_text("def test_new(): pass\n")
    tool(repo, patch("backend/code.py"), "apply_patch")
    fill_plan(repo, data)
    prompt(repo, "APPROVE PLAN sample")
    tool(repo, patch("backend/code.py"), "apply_patch")


def test_subdirectory_and_absolute_patch_paths(repo):
    execute(repo)
    payload = event(
        repo,
        "PreToolUse",
        tool_name="apply_patch",
        tool_input={"command": patch("code.py")},
    )
    payload["cwd"] = str(repo / "backend")
    guard.handle(repo, payload)
    tool(repo, patch(str(repo / "backend/code.py")), "apply_patch")


def test_approval_adapter_records_only_in_disposable_workspace(repo):
    start(repo)
    fill_intent(repo)
    payload = event(repo, "UserPromptSubmit", prompt="APPROVE INTENT sample")
    result = subprocess.run(
        [sys.executable, str(BIN / "approve_hook.py"), "--client", "codex"],
        cwd=repo,
        input=json.dumps(
            {
                **payload,
                "session_id": payload["session_id"].removeprefix("codex:"),
                "turn_id": payload["turn_id"].removeprefix("codex:"),
            }
        ),
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0
    assert lib.load_state(repo)["phase"] == "PLAN"


def test_missing_hook_fields_fail_closed(repo):
    result = subprocess.run(
        [sys.executable, str(BIN / "guard.py"), "--client", "codex"],
        cwd=repo,
        input="{}",
        text=True,
        capture_output=True,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert "AIDLC: Missing hook field cwd" in result.stderr


def test_prompt_hook_denial_reports_reason_on_stderr(repo):
    start(repo)
    payload = event(repo, "UserPromptSubmit", prompt="APPROVE INTENT sample")
    result = subprocess.run(
        [sys.executable, str(BIN / "approve_hook.py"), "--client", "codex"],
        cwd=repo,
        input=json.dumps(
            {
                **payload,
                "session_id": payload["session_id"].removeprefix("codex:"),
                "turn_id": payload["turn_id"].removeprefix("codex:"),
            }
        ),
        text=True,
        capture_output=True,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert "AIDLC: Resolve placeholders" in result.stderr
    assert not lib.load_state(repo)["approvals"]


def test_reading_hook_source_is_allowed_without_executing_it(repo):
    start(repo)
    tool(repo, "cat .aidlc/bin/approve_hook.py .aidlc/bin/guard.py")
    tool(repo, "rg -n 'def handle' .aidlc/bin/approve_hook.py")
    with pytest.raises(lib.Error):
        tool(repo, "python .aidlc/bin/approve_hook.py")
