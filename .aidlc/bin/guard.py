"""Conservative tool guard. Shell checks are guardrails, not an OS sandbox."""

import os
import re
import shlex
import sys
from pathlib import Path

from lib import (
    Error,
    active,
    allowed,
    config,
    hook_payload,
    load_state,
    locked,
    normalized,
    record_seen,
    root_at,
    secret,
    sync,
)


def patch_paths(patch):
    if (
        not isinstance(patch, str)
        or not patch.startswith("*** Begin Patch\n")
        or not patch.rstrip().endswith("*** End Patch")
    ):
        raise Error("Unsupported patch format")
    paths = re.findall(
        r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", patch, re.M
    )
    if not paths:
        raise Error("No patch paths found")
    return paths


def relative(root, value, cwd):
    path = Path(value)
    candidate = path if path.is_absolute() else Path(cwd) / path
    try:
        rel = candidate.relative_to(root).as_posix()
    except ValueError as exc:
        raise Error("Operation outside repository") from exc
    return normalized(root, rel)


def safe_read(root, value, cwd):
    if secret(root, value):
        raise Error("Secret files cannot be read, searched, or written")
    candidate = Path(value) if Path(value).is_absolute() else Path(cwd) / value
    if candidate.exists():
        if not candidate.resolve().is_relative_to(root) or candidate.is_symlink():
            raise Error("Read outside repository or through symlink")
        if candidate.is_dir():
            for directory, dirs, files in os.walk(candidate, followlinks=False):
                dirs[:] = [
                    d
                    for d in dirs
                    if d not in [".git", "node_modules", ".venv", "__pycache__"]
                ]
                if any(secret(root, p) for p in files + dirs):
                    raise Error(
                        "Recursive read may include secrets; use explicit safe files"
                    )


def shell_words(command):
    # Avoid interpreting arbitrary shell grammar, pipelines, substitutions or stdin scripts.
    if not isinstance(command, str):
        raise Error("Missing command string")
    quote, escaped = None, False
    for char in command:
        if escaped:
            escaped = False
            continue
        if char == "\\" and quote != "'":
            escaped = True
        elif quote == "'":
            if char == "'":
                quote = None
        elif char in "`$" or (quote is None and char in "\n\r;&|<>()*?[]{}"):
            raise Error(
                "Use a single direct command without shell expansion, pipes, or redirects"
            )
        elif char == quote:
            quote = None
        elif quote is None and char in "'\"":
            quote = char
    words = shlex.split(command)
    if not words:
        raise Error("Empty command")
    return words


def gate_call(root, words, cwd):
    if len(words) < 3 or not re.fullmatch(
        r"python(?:3(?:\.\d+)?)?", Path(words[0]).name
    ):
        return None
    try:
        path = relative(root, words[1], cwd)
    except Error:
        return None
    return words[2:] if path == ".aidlc/bin/gate.py" else None


def shell_guard(root, payload, state):
    command = payload["tool_input"].get("command")
    # Secret restrictions also apply while no feature is active.
    if not isinstance(command, str):
        raise Error("Missing shell command")
    for token in shlex.split(command):
        if secret(root, token.strip("'\"")) or secret(root, token.split(":", 1)[-1]):
            raise Error("Secret files cannot be read, searched, or written")
    if not state:
        # Even inactive hooks must safely attest an exact gate start, never a command substring.
        try:
            words = shell_words(command)
        except Error:
            raise Error(
                "Use direct commands while AIDLC hooks enforce secret protection"
            )
        if Path(words[0]).name in ["cat", "grep", "rg", "head", "tail", "sed", "find"]:
            for word in words[1:]:
                safe_read(root, word, payload["cwd"])
        return gate_call(root, words, payload["cwd"])
    words = shell_words(command)
    name = Path(words[0]).name
    args = gate_call(root, words, payload["cwd"])
    if args is not None:
        if not args or args[0] not in ["start", "status", "check", "allowed"]:
            raise Error("Unsupported gate command; only the human prompt hook approves")
        return args
    if name in ["codex", "claude"]:
        raise Error("Nested agent sessions are disabled while a feature is active")
    if name in ["cat", "grep", "rg", "ls", "head", "tail", "pwd", "wc"]:
        if name == "rg" and any(
            word == "--pre" or word.startswith("--pre=") for word in words
        ):
            raise Error("Search preprocessors can execute code and are not allowed")
        if name in ["grep", "rg"] and len(words) <= 2:
            safe_read(root, ".", payload["cwd"])
        for word in words[1:]:
            safe_read(root, word, payload["cwd"])
        return None
    if name == "git":
        if len(words) < 2 or words[1].startswith("-"):
            raise Error("Git global options are not supported while active")
        operation = words[1]
        if operation in ["log", "diff", "show", "status", "rev-parse", "ls-files"]:
            if any(
                word.startswith(("--output", "--ext-diff", "--textconv"))
                for word in words
            ):
                raise Error("Git output/external execution options are not allowed")
            if operation in ["log", "diff", "show"]:
                from lib import git

                tracked = git(root, "ls-files", "-z", binary=True).decode().split("\0")
                if any(secret(root, path) for path in tracked):
                    raise Error(
                        "Repository tracks secret paths; content inspection is blocked"
                    )
            return None
        if state["phase"] != "EXECUTE":
            raise Error("Git mutations require an approved current plan")
        if operation == "add":
            paths = [p for p in words[2:] if p != "--"]
            if not paths or any(
                p.startswith("-")
                or not allowed(root, state, relative(root, p, payload["cwd"]))
                for p in paths
            ):
                raise Error("Stage only explicit planned files")
            return None
        if operation == "switch" and words[2:] == [
            "-c",
            state["branch"],
            state["base_branch"],
        ]:
            return None
        if operation == "commit":
            if not config(root).get("commits_enabled", True):
                raise Error("Commits are disabled by repository configuration")
            # No alternate hooks/config, interactive editors, amend, or file path options.
            if len(words) != 4 or words[2] != "-m":
                raise Error("Only git commit -m <message> is supported")
            from lib import git

            if git(root, "branch", "--show-current") != state["branch"]:
                raise Error("Commit only on the feature branch")
            staged = git(root, "diff", "--cached", "--name-only", "-z", binary=True)
            for path in filter(None, staged.decode().split("\0")):
                if not allowed(root, state, path):
                    raise Error(f"Staged file outside approved plan: {path}")
            return None
        if operation == "push":
            raise Error("Use the checked deliver.py draft command to push")
        raise Error("Git operation is not allowed in this phase")
    if name == "gh":
        raise Error("Use deliver.py draft or ready for checked PR operations")
    if state["phase"] == "EXECUTE":
        if re.fullmatch(r"python(?:3(?:\.\d+)?)?", name) and len(words) >= 2:
            try:
                script = relative(root, words[1], payload["cwd"])
            except Error:
                script = None
            if script == ".aidlc/bin/verify.py" and words[2:] in [[], ["--full"]]:
                return None
            if (
                script in [".aidlc/bin/review.py", ".aidlc/bin/pr_body.py"]
                and words[2:] == []
            ):
                return None
            if script == ".aidlc/bin/deliver.py" and words[2:] in [
                ["draft"],
                ["ready"],
            ]:
                return None
        if name == "bash" and len(words) >= 2:
            script = relative(root, words[1], payload["cwd"])
            if script == "scripts/test_backend.sh":
                return None
        # Backend checks must use the local-only runner, not development settings.
        # Trusted test runners still execute repository code, not an OS sandbox.
        if name == "npm" and words[1:] in [
            ["test", "--", "--watch=false", "--browsers=ChromeHeadless"],
            ["run", "build"],
        ]:
            return None
    raise Error(
        "Unsupported command while active; use planned patches and supported test commands"
    )


def handle(root, payload):
    state = sync(root, load_state(root)) if active(root) else None
    tool = payload.get("tool_name")
    data = payload.get("tool_input")
    if not isinstance(data, dict):
        raise Error("Unsupported tool input")
    if tool == "apply_patch":
        for path in patch_paths(data.get("command")):
            path = relative(root, path, payload["cwd"])
            if secret(root, path):
                raise Error("Secret files cannot be edited")
            if state and not allowed(root, state, path):
                raise Error(f"Path not allowed in {state['phase']}: {path}")
    elif tool in ("Edit", "Write"):
        value = data.get("file_path")
        if not isinstance(value, str) or not value:
            raise Error("Missing file_path")
        path = relative(root, value, payload["cwd"])
        if secret(root, path):
            raise Error("Secret files cannot be edited")
        if state and not allowed(root, state, path):
            raise Error(f"Path not allowed in {state['phase']}: {path}")
    elif tool in ("Read", "Grep", "Glob"):
        value = data.get("file_path") if tool == "Read" else data.get("path", ".")
        if not isinstance(value, str) or not value:
            raise Error("Missing read/search path")
        if tool == "Read":
            relative(root, value, payload["cwd"])
        safe_read(root, value, payload["cwd"])
        if tool == "Glob" and secret(root, data.get("pattern", "")):
            raise Error("Secret file patterns cannot be searched")
    elif tool in ("AskUserQuestion", "TodoWrite"):
        pass  # Conversation/task metadata, not repository mutation or delegation.
    elif tool == "Bash":
        args = shell_guard(root, payload, state)
        if payload.get("tool_use_id"):
            from format_hook import before_shell

            before_shell(root, payload)
        if args and args[0] == "start":
            if payload.get("agent_id") or payload.get("agent_type"):
                raise Error("Subagents cannot start features")
            record_seen(root, payload, start_args=args, consumed=False)
            return
    elif state:
        raise Error(
            "Only guarded shell and patch tools are enabled while a feature is active"
        )
    else:
        # Inactive workflow must not disable unrelated tools. Reject explicit secret paths.
        def inspect(value):
            if isinstance(value, str) and secret(root, value):
                raise Error("Secret files cannot be accessed")
            if isinstance(value, dict):
                for item in value.values():
                    inspect(item)
            if isinstance(value, list):
                for item in value:
                    inspect(item)

        inspect(data)
    record_seen(root, payload)


if __name__ == "__main__":
    try:
        payload = hook_payload("PreToolUse")
        root = root_at(payload["cwd"])
        with locked(root):
            handle(root, payload)
    except (Error, OSError, ValueError, KeyError, TypeError) as exc:
        # Exit 2 uses stderr; stdout JSON is the alternative exit-0 protocol.
        print(f"AIDLC: {exc}", file=sys.stderr)
        sys.exit(2)
