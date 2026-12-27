"""AIDLC state and validation. Standard library only; Python 3.11+."""

from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path


class Error(ValueError):
    pass


def git(root, *args, binary=False):
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if result.returncode:
        raise Error(result.stderr.decode(errors="replace").strip())
    return result.stdout if binary else result.stdout.decode().strip()


def root_at(cwd=None):
    return Path(git(Path(cwd or os.getcwd()), "rev-parse", "--show-toplevel")).resolve()


def config(root):
    return read(root / ".aidlc/config.json")


def read(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError) as exc:
        raise Error(f"Cannot read {path.name}: {exc}") from exc


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".aidlc-", dir=path.parent)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(value, stream, indent=2)
            stream.write("\n")
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


@contextlib.contextmanager
def locked(root):
    directory = root / ".aidlc/work"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def doc_hash(path):
    return digest(path.read_bytes()) if path.is_file() else None


def feature_dir(root, feature):
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", feature) or len(feature) > 64:
        raise Error("Feature id must be a lowercase slug of at most 64 characters")
    directory = root / ".aidlc/work" / feature
    if directory.resolve() != directory:
        raise Error("Feature workspace must not be a symlink")
    return directory


def active(root):
    pointer = root / ".aidlc/work/.active.json"
    return read(pointer).get("id") if pointer.exists() else None


def load_state(root, feature=None):
    feature = feature or active(root)
    if not feature:
        raise Error("No active feature")
    return read(feature_dir(root, feature) / "state.json")


def save_state(root, state):
    write(feature_dir(root, state["id"]) / "state.json", state)


def sync(root, state):
    """Invalidate downstream approvals; called inside the repository state lock."""
    if state["phase"] == "DONE":
        return state
    directory = feature_dir(root, state["id"])
    approvals = state["approvals"]
    if approvals.get("intent", {}).get("sha256") != doc_hash(directory / "intent.md"):
        approvals.clear()
        state["phase"] = "INTENT"
    elif approvals.get("plan", {}).get("sha256") != doc_hash(directory / "plan.md"):
        approvals.pop("plan", None)
        approvals.pop("delivery", None)
        state["phase"] = "PLAN"
    else:
        state["phase"] = "EXECUTE"
        delivery = approvals.get("delivery")
        if delivery:
            from evidence import binding

            if any(
                delivery.get(k) != v for k, v in binding(root, state).items()
            ) or delivery.get("review_hash") != doc_hash(directory / "review.json"):
                approvals.pop("delivery", None)
    save_state(root, state)
    return state


def secret(root, path):
    parts = Path(path).parts
    patterns = config(root)["secret_globs"]
    return any(
        not part.endswith(".example")
        and any(fnmatch.fnmatchcase(part, pattern) for pattern in patterns)
        for part in parts
    )


def normalized(root, value):
    if (
        not isinstance(value, str)
        or not value
        or any(c in value for c in "\x00\n\r*?[]")
    ):
        raise Error("Paths must be literal, nonempty paths without glob syntax")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != value:
        raise Error(f"Use a canonical repository-relative path: {value}")
    resolved = (root / path).resolve()
    if not resolved.is_relative_to(root) or resolved != root / path:
        raise Error(f"Symlink or outside-repository path: {value}")
    return value


def protected(path):
    return (
        path == ".aidlc"
        or path.startswith(".aidlc/")
        or path == ".codex"
        or path.startswith(".codex/")
        or path == ".git"
        or path.startswith(".git/")
        or path == ".agents"
        or path.startswith(".agents/")
        or path == ".claude"
        or path.startswith(".claude/")
    )


def section(text, title):
    match = re.search(
        r"^## " + re.escape(title) + r"\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S
    )
    if not match or not match[1].strip():
        raise Error(f"Missing or empty section: {title}")
    return match[1].strip()


def intent_check(root, state):
    text = (feature_dir(root, state["id"]) / "intent.md").read_text()
    if section(text, "Source") != state["requirement"].strip():
        raise Error("Source requirement must remain verbatim")
    for title in [
        "Problem",
        "Does this need code?",
        "Acceptance criteria",
        "Scope",
        "Codebase findings",
        "Assumptions",
        "Open questions",
        "Risks",
    ]:
        value = section(text, title)
        if "[TODO]" in value or "[OPEN]" in value:
            raise Error(f"Resolve placeholders and open questions in {title}")
    criteria = re.findall(
        r"^\s*(?:- )?(AC[1-9][0-9]*):\s*(.+)$",
        section(text, "Acceptance criteria"),
        re.M,
    )
    if not criteria or len({ac for ac, _ in criteria}) != len(criteria):
        raise Error("Define unique acceptance criteria AC1..n")
    if {ac for ac, _ in criteria} != {f"AC{i}" for i in range(1, len(criteria) + 1)}:
        raise Error("Number acceptance criteria consecutively from AC1")
    for ac, description in criteria:
        if not all(
            re.search(r"\b" + word + r"\b", description, re.I)
            for word in ["Given", "When", "Then"]
        ):
            raise Error(f"{ac} needs Given/When/Then")
    return {ac for ac, _ in criteria}


def plan_check(root, state):
    acs = intent_check(root, state)
    text = (feature_dir(root, state["id"]) / "plan.md").read_text()
    if "[TODO]" in text or "[OPEN]" in text:
        raise Error("Resolve plan placeholders and open questions")
    for title in ["Approach", "Steps", "Test strategy", "Rollout", "Plan amendments"]:
        section(text, title)
    blocks = re.findall(r"^```json aidlc-plan\s*\n(.*?)^```\s*$", text, re.M | re.S)
    if len(blocks) != 1:
        raise Error("Provide exactly one json aidlc-plan block")
    try:
        plan = json.loads(blocks[0])
        files, tests, steps = plan["files"], plan["tests"], plan["steps"]
        if (
            not all(isinstance(x, list) for x in [files, tests, steps])
            or not files
            or not steps
        ):
            raise Error("Plan needs nonempty files and steps, plus a tests list")
        paths = set()
        for item in files:
            path = normalized(root, item["path"])
            if protected(path) or secret(root, path) or path in paths:
                raise Error(f"Protected, secret, or duplicate plan path: {path}")
            serves = item.get("serves", [])
            if not isinstance(serves, list) or not set(serves) <= acs:
                raise Error(f"Unknown AC for {path}")
            if not serves and (
                not isinstance(item.get("why"), str) or not item["why"].strip()
            ):
                raise Error(f"Explain why {path} is needed")
            paths.add(path)
        step_ids, stepped = set(), set()
        for step in steps:
            if not re.fullmatch(r"S[1-9][0-9]*", step["id"]) or step["id"] in step_ids:
                raise Error("Step ids must be unique S1..n")
            if (
                not step["title"].strip()
                or not step["files"]
                or not set(step["files"]) <= paths
            ):
                raise Error("Each step needs a title and declared files")
            step_ids.add(step["id"])
            stepped.update(step["files"])
        if stepped != paths:
            raise Error("Every planned file must belong to a step")
        covered, test_paths = set(), set()
        for test in tests:
            path = test["path"]
            if path not in paths or path in test_paths or type(test["new"]) is not bool:
                raise Error("Tests need unique declared paths and boolean new")
            if test["new"] and not test.get("why_new_file", "").strip():
                raise Error("New test files require a reason")
            if not test["cases"]:
                raise Error("Test files need cases")
            for case in test["cases"]:
                covers = case["covers"]
                if (
                    not case["name"].strip()
                    or not case["seam"].strip()
                    or not covers
                    or not set(covers) <= acs
                ):
                    raise Error("Test cases need a name, seam, and valid AC coverage")
                covered.update(covers)
            test_paths.add(path)
        for waiver in plan.get("waivers", []):
            if waiver["ac"] not in acs or not waiver["reason"].strip():
                raise Error("Waivers need a valid AC and explicit reason")
            covered.add(waiver["ac"])
        if covered != acs:
            raise Error("Every AC needs a covering test case or explicit waiver")
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise Error(f"Invalid plan: {exc}") from exc
    publication_check(plan)
    return plan


def allowed(root, state, path):
    path = normalized(root, path)
    if secret(root, path):
        return False
    directory = f".aidlc/work/{state['id']}/"
    if (
        path.startswith(directory)
        and "/" not in path[len(directory) :]
        and path.endswith(".md")
    ):
        return True
    if protected(path) or state["phase"] != "EXECUTE":
        return False
    plan = plan_check(root, state)
    listed = {item["path"] for item in plan["files"]}
    # Context files require explicit inclusion, even if always_allowed contains them.
    if Path(path).name == "AGENTS.md" or path in config(root)["context_files"]:
        return path in listed
    return path in listed or path in config(root)["always_allowed"]


def fingerprint(root):
    base = git(root, "merge-base", "HEAD", config(root)["base_branch"])
    paths = git(root, "diff", "--name-only", "--no-renames", "-z", base, binary=True)
    for raw in filter(None, paths.split(b"\0")):
        path = normalized(root, raw.decode())
        if secret(root, path):
            raise Error("Changed secret cannot be fingerprinted")
    changes = git(
        root, "diff", "--binary", "--no-ext-diff", "--no-textconv", base, binary=True
    )
    untracked = git(
        root, "ls-files", "--others", "--exclude-standard", "-z", binary=True
    )
    for raw in sorted(filter(None, untracked.split(b"\0"))):
        path = raw.decode()
        normalized(root, path)
        if secret(root, path):
            raise Error("Untracked secret cannot be fingerprinted")
        changes += b"\0untracked\0" + raw + b"\0" + (root / path).read_bytes()
    return {"merge_base": base, "sha256": digest(changes)}


def record_seen(root, payload, **extra):
    path = root / ".aidlc/work/.hooks-seen.json"
    seen = read(path) if path.exists() else {}
    event = payload["hook_event_name"]
    seen[event] = {
        "at": now(),
        "session_id": payload["session_id"],
        "turn_id": payload["turn_id"],
        **extra,
    }
    write(path, seen)


def normalize_hook(payload, event, client):
    """Validate the CLI boundary; never invent a missing prompt/turn identifier."""
    if not isinstance(payload, dict) or client not in ("codex", "claude"):
        raise Error("Unsupported hook payload/client")
    payload = dict(payload)
    identifier = "prompt_id" if client == "claude" else "turn_id"
    for key in ["cwd", "session_id", identifier, "hook_event_name"]:
        if not isinstance(payload.get(key), str) or not payload[key]:
            raise Error(f"Missing hook field {key}; check CLI compatibility")
    if payload["hook_event_name"] != event:
        raise Error("Wrong hook event")
    payload["client"] = client
    # Namespacing prevents accidental cross-client receipt/session reuse.
    payload["session_id"] = f"{client}:{payload['session_id']}"
    payload["turn_id"] = f"{client}:{payload[identifier]}"
    return payload


def hook_payload(event):
    import sys

    if len(sys.argv) != 3 or sys.argv[1] != "--client":
        raise Error("Hook registration must specify --client codex or claude")
    return normalize_hook(json.load(sys.stdin), event, sys.argv[2])


def publication_check(plan):
    """Validate publication fields without pretending to grade prose quality."""
    pr = plan.get("pr")
    if not isinstance(pr, dict):
        raise Error("Plan needs pr fields; amend plan.md and request plan approval")

    def prose(value, label):
        if not isinstance(value, str) or not value.strip():
            raise Error(f"PR {label} must be nonempty text")
        return value

    title = prose(pr.get("title"), "title")
    if len(title) > 72 or title != title.strip() or any(ord(c) < 32 for c in title):
        raise Error("PR title must be one trimmed line of at most 72 characters")
    prose(pr.get("changes"), "changes")
    usage = pr.get("usage")
    if not isinstance(usage, list):
        raise Error("PR usage must be a list")
    omission = pr.get("usage_omission_reason", "")
    if not isinstance(omission, str) or (usage and omission.strip()):
        raise Error("PR usage and omission reason must not conflict")
    if not usage:
        prose(omission, "usage omission reason")
    for item in usage:
        if not isinstance(item, dict):
            raise Error("Each PR usage entry must be an object")
        if item.get("audience") not in (
            "end user",
            "administrator",
            "developer",
            "operator",
        ):
            raise Error("PR usage needs a supported audience")
        prerequisites, steps = item.get("prerequisites"), item.get("steps")
        if (
            not isinstance(prerequisites, list)
            or not isinstance(steps, list)
            or not steps
        ):
            raise Error("PR usage needs prerequisite and nonempty step lists")
        for value in prerequisites + steps:
            prose(value, "usage instruction")
        prose(item.get("expected_result"), "expected result")
        example = item.get("example")
        if example is not None:
            if not isinstance(example, dict) or example.get("language") not in (
                "text",
                "bash",
                "json",
                "http",
                "python",
                "typescript",
            ):
                raise Error("PR example needs a supported code language")
            prose(example.get("code"), "example code")
    limitations = pr.get("limitations")
    if not isinstance(limitations, list):
        raise Error("PR limitations must be a list (empty if none)")
    for value in limitations:
        prose(value, "limitation")
    diagram = pr.get("diagram")
    if diagram is not None:
        if not isinstance(diagram, dict):
            raise Error("PR diagram must be an object or null")
        source = prose(diagram.get("mermaid"), "diagram source")
        prose(diagram.get("explanation"), "diagram explanation")
        if not re.match(
            r"^(?:flowchart\s+(?:LR|RL|TB|TD|BT)|sequenceDiagram)\s*(?:\n|$)", source
        ):
            raise Error("PR diagram must be a flowchart or sequence diagram")
        if len(source.splitlines()) > 25 or "```" in source or "%%{" in source:
            raise Error(
                "Keep PR diagrams within 25 lines, without fences or directives"
            )
    return pr
