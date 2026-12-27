"""Best-effort, non-blocking formatting of files edited by the completed tool."""

import json
import re
import subprocess
import sys
from pathlib import Path

from lib import (
    Error,
    active,
    allowed,
    doc_hash,
    git,
    hook_payload,
    load_state,
    locked,
    normalized,
    protected,
    read,
    record_seen,
    root_at,
    secret,
    sync,
    write,
)


def formattable(root, path):
    return (
        not protected(path)
        and not secret(root, path)
        and (
            path.endswith(".py")
            or (
                path.startswith("frontend/")
                and Path(path).suffix in [".ts", ".html", ".scss"]
            )
        )
    )


def snapshot(root):
    names = git(
        root,
        "ls-files",
        "--cached",
        "--others",
        "--exclude-standard",
        "-z",
        binary=True,
    )
    return {
        name: doc_hash(root / normalized(root, name))
        for name in names.decode().split("\0")
        if name and formattable(root, name) and (root / name).is_file()
    }


def receipt(root, payload):
    key = payload.get("tool_use_id", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        raise Error("Missing or invalid formatting tool id")
    return root / ".aidlc/work/.format-before" / (key + ".json")


def before_shell(root, payload):
    write(receipt(root, payload), snapshot(root))


def edited_paths(root, payload):
    from guard import patch_paths, relative

    if payload.get("tool_name") in ("Edit", "Write"):
        return [relative(root, payload["tool_input"]["file_path"], payload["cwd"])]
    if payload.get("tool_name") == "apply_patch":
        return [
            relative(root, p, payload["cwd"])
            for p in patch_paths(payload["tool_input"]["command"])
        ]
    if payload.get("tool_name") == "Bash":
        path = receipt(root, payload)
        if not path.exists():
            return (
                []
            )  # Never reformat an unrelated dirty file without a before snapshot.
        before = read(path)
        path.unlink()
        return [p for p, digest in snapshot(root).items() if before.get(p) != digest]
    return []


def format_files(root, paths, state=None):
    warnings = []
    for path in sorted(set(paths)):
        normalized(root, path)
        if not formattable(root, path) or not (root / path).is_file():
            continue
        if state and not allowed(root, state, path):
            continue
        if path.endswith(".py"):
            commands = [
                [
                    str(root / "backend/.venv/bin/isort"),
                    "--settings-path",
                    str(root / "backend/setup.cfg"),
                    path,
                ],
                [str(root / "backend/.venv/bin/black"), path],
            ]
        else:
            commands = [
                [
                    "node",
                    str(root / "frontend/node_modules/prettier/bin/prettier.cjs"),
                    "--write",
                    path,
                ]
            ]
        for command in commands:
            try:
                result = subprocess.run(
                    command, cwd=root, capture_output=True, text=True, timeout=30
                )
                if result.returncode:
                    warnings.append(
                        f"Formatter failed for {path}: {result.stderr.strip()[:300]}"
                    )
            except (OSError, subprocess.TimeoutExpired) as exc:
                warnings.append(f"Formatter unavailable for {path}: {exc}")
    return warnings


def handle(root, payload):
    with locked(root):
        record_seen(root, payload)
        state = sync(root, load_state(root)) if active(root) else None
        paths = edited_paths(root, payload)
        return format_files(root, paths, state)


if __name__ == "__main__":
    try:
        payload = hook_payload("PostToolUse")
        warnings = handle(root_at(payload["cwd"]), payload)
        if warnings:
            print(
                json.dumps(
                    {"systemMessage": "AIDLC formatting: " + "; ".join(warnings)}
                )
            )
    except Exception as exc:
        # Formatting is never a gate; deterministic verify checks remain authoritative.
        print(json.dumps({"systemMessage": f"AIDLC formatting skipped: {exc}"}))
    sys.exit(0)
