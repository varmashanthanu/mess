"""CLI contract tests in disposable repositories, never live approval records."""

import json
import subprocess
import sys

import pytest
import approve_hook
import format_hook
import gate
import guard
import lib
from test_gates import BIN, execute, fill_intent, fill_plan, repo, tool  # noqa: F401


def client_event(root, client, event, **fields):
    raw = {
        "cwd": str(root),
        "session_id": "fixture-session",
        "hook_event_name": event,
        ("prompt_id" if client == "claude" else "turn_id"): "fixture-prompt",
        **fields,
    }
    return lib.normalize_hook(raw, event, client)


@pytest.mark.parametrize("client", ["codex", "claude"])
def test_gate_sequence_and_document_invalidation(repo, client):
    def prompt(text, **extra):
        approve_hook.handle(
            repo, client_event(repo, client, "UserPromptSubmit", prompt=text, **extra)
        )

    def edit():
        fields = {
            "tool_name": "Edit",
            "tool_input": {"file_path": str(repo / "backend/code.py")},
        }
        if client == "codex":
            fields = {
                "tool_name": "apply_patch",
                "tool_input": {
                    "command": "*** Begin Patch\n*** Update File: backend/code.py\n@@\n-a\n+b\n*** End Patch\n"
                },
            }
        guard.handle(repo, client_event(repo, client, "PreToolUse", **fields))

    prompt("Build the fixture")
    guard.handle(
        repo,
        client_event(
            repo,
            client,
            "PreToolUse",
            tool_name="Bash",
            tool_input={
                "command": 'python .aidlc/bin/gate.py start "Fixture feature" --id sample'
            },
        ),
    )
    gate.start(
        repo,
        "Fixture feature",
        "sample",
        ["start", "Fixture feature", "--id", "sample"],
    )
    with pytest.raises(lib.Error, match="Path not allowed"):
        edit()
    fill_intent(repo)
    prompt("APPROVE INTENT sample", agent_id="child")
    assert not lib.load_state(repo)["approvals"]
    prompt("APPROVE INTENT sample")
    fill_plan(repo)
    prompt("APPROVE PLAN sample")
    edit()
    path = repo / ".aidlc/work/sample/plan.md"
    path.write_text(path.read_text() + "\nA changed approach.\n")
    with pytest.raises(lib.Error, match="Path not allowed in PLAN"):
        edit()
    assert "plan" not in lib.load_state(repo)["approvals"]


@pytest.mark.parametrize(
    "client,missing", [("claude", "prompt_id"), ("codex", "turn_id")]
)
def test_missing_identifier_is_not_fabricated(repo, client, missing):
    with pytest.raises(lib.Error, match=missing):
        lib.normalize_hook(
            {
                "cwd": str(repo),
                "session_id": "s",
                "hook_event_name": "UserPromptSubmit",
            },
            "UserPromptSubmit",
            client,
        )


@pytest.mark.parametrize("kind", ["Edit", "Write"])
@pytest.mark.parametrize(
    "path",
    [
        ".claude/settings.json",
        ".claude/skills/aidlc/SKILL.md",
        "backend/unplanned.py",
        "backend/.env.test",
    ],
)
def test_claude_mutations_obey_scope(repo, kind, path):
    execute(repo)
    with pytest.raises(lib.Error):
        guard.handle(
            repo,
            client_event(
                repo,
                "claude",
                "PreToolUse",
                tool_name=kind,
                tool_input={"file_path": str(repo / path)},
            ),
        )


def test_claude_reads_and_questions_work_during_intent(repo):
    from test_gates import start

    start(repo)
    for name, data in [
        ("Read", {"file_path": str(repo / "backend/code.py")}),
        ("Grep", {"path": str(repo / "backend"), "pattern": "value"}),
        ("Glob", {"path": str(repo / "backend"), "pattern": "*.py"}),
        ("AskUserQuestion", {"questions": []}),
    ]:
        guard.handle(
            repo,
            client_event(repo, "claude", "PreToolUse", tool_name=name, tool_input=data),
        )
    (repo / "backend/.env").write_text("fixture-only")
    with pytest.raises(lib.Error, match="secrets"):
        guard.handle(
            repo,
            client_event(
                repo,
                "claude",
                "PreToolUse",
                tool_name="Grep",
                tool_input={"path": str(repo / "backend"), "pattern": "value"},
            ),
        )


def test_claude_formatter_selects_tool_file(repo):
    payload = client_event(
        repo,
        "claude",
        "PostToolUse",
        tool_name="Write",
        tool_input={"file_path": str(repo / "backend/code.py")},
    )
    assert format_hook.edited_paths(repo, payload) == ["backend/code.py"]


def test_disabled_commits_are_enforced(repo):
    execute(repo)
    cfg = lib.config(repo)
    cfg["commits_enabled"] = False
    lib.write(repo / ".aidlc/config.json", cfg)
    with pytest.raises(lib.Error, match="Commits are disabled"):
        tool(repo, 'git commit -m "not allowed"')


@pytest.mark.parametrize(
    "kind", ["Agent", "Task", "CronCreate", "mcp__anything__write"]
)
def test_active_flow_blocks_uncovered_tools(repo, kind):
    execute(repo)
    with pytest.raises(lib.Error):
        guard.handle(
            repo,
            client_event(repo, "claude", "PreToolUse", tool_name=kind, tool_input={}),
        )


def test_claude_hook_process_denies_secret_edit(repo):
    raw = {
        "cwd": str(repo),
        "session_id": "fixture",
        "prompt_id": "fixture",
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(repo / ".env")},
    }
    result = subprocess.run(
        [sys.executable, str(BIN / "guard.py"), "--client", "claude"],
        input=json.dumps(raw),
        text=True,
        capture_output=True,
        cwd=repo,
    )
    assert result.returncode == 2
    assert "Secret files cannot be edited" in result.stderr
    assert not (repo / ".env").exists()


@pytest.mark.parametrize(
    "command", ["python -m pytest", "python manage.py test", "python manage.py check"]
)
def test_backend_commands_must_use_local_runner(repo, command):
    execute(repo)
    with pytest.raises(lib.Error, match="Unsupported command"):
        tool(repo, command)
