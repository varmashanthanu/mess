"""Feature lifecycle commands. Deliberately provides no approval command."""

import argparse
import datetime as dt
import json
import re
import sys

from lib import (
    Error,
    active,
    allowed,
    config,
    feature_dir,
    git,
    intent_check,
    load_state,
    locked,
    now,
    plan_check,
    read,
    root_at,
    save_state,
    sync,
    write,
)


def start(root, request, feature, argv):
    receipt_path = root / ".aidlc/work/.hooks-seen.json"
    if not receipt_path.exists():
        raise Error(
            "Hooks not proven live. Inspect /hooks in your CLI and trust the project first."
        )
    seen = read(receipt_path)
    prompt, guard = seen.get("UserPromptSubmit", {}), seen.get("PreToolUse", {})
    today = now()[:10]
    if (
        prompt.get("at", "")[:10] != today
        or guard.get("start_args") != argv
        or guard.get("session_id") != prompt.get("session_id")
        or guard.get("turn_id") != prompt.get("turn_id")
        or guard.get("consumed")
    ):
        raise Error(
            "Start requires today's human prompt and this exact guarded command in the same turn"
        )
    age = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(guard["at"])
    if not 0 <= age.total_seconds() <= 60:
        raise Error("Start hook receipt expired; rerun through your hook-enabled CLI")
    seen["PreToolUse"]["consumed"] = True
    write(receipt_path, seen)
    existing = (
        feature_dir(root, request)
        if re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", request)
        else None
    )
    resume = existing is not None and (existing / "state.json").exists()
    feature = (
        request
        if resume
        else feature
        or re.sub(r"[^a-z0-9]+", "-", request.lower()).strip("-")[:48].rstrip("-")
    )
    directory = feature_dir(root, feature)
    current = active(root)
    if current and current != feature:
        raise Error(f"Pause active feature {current} before starting another")
    if resume:
        state = load_state(root, feature)
        if state["base_branch"] != config(root)["base_branch"]:
            raise Error(
                "Feature base differs from repository configuration; preserve the old "
                "workspace and start a new feature with fresh approvals on the current base"
            )
        state = sync(root, state)
        if state["phase"] == "DONE":
            raise Error("Feature is DONE; start a new feature id")
        # Bind subsequent human prompts to the resuming session; document hashes still apply.
        state["session_id"] = guard["session_id"]
    else:
        if directory.exists():
            raise Error("Feature id already exists; resume it by id")
        if not request.strip():
            raise Error("Requirement cannot be empty")
        base = config(root)["base_branch"]
        git(root, "rev-parse", "--verify", base)
        directory.mkdir(parents=True)
        state = {
            "schema_version": 1,
            "id": feature,
            "requirement": request,
            "phase": "INTENT",
            "session_id": guard["session_id"],
            "created_at": now(),
            "approvals": {},
            "review_extensions": 0,
            "base_branch": base,
            "branch": f"feat/{feature}",
        }
        for name in ["intent.md", "plan.md"]:
            template = (root / ".aidlc/templates" / name).read_text()
            (directory / name).write_text(
                template.replace("{{id}}", feature).replace("{{requirement}}", request)
            )
        (directory / "progress.md").write_text(
            "## Handoff\nExplore the code and complete intent.md.\n\n## Decisions\n\n## Learnings\n"
        )
    save_state(root, state)
    write(root / ".aidlc/work/.active.json", {"id": feature})
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("start")
    create.add_argument("request")
    create.add_argument("--id")
    sub.add_parser("status")
    sub.add_parser("check")
    allow = sub.add_parser("allowed")
    allow.add_argument("paths", nargs="+")
    args = parser.parse_args()
    root = root_at()
    with locked(root):
        if args.command == "start":
            result = start(root, args.request, args.id, sys.argv[1:])
        elif args.command == "status" and not active(root):
            result = {"active": None}
        else:
            state = sync(root, load_state(root))
            if args.command == "status":
                result = state
            elif args.command == "check":
                if state["phase"] == "INTENT":
                    intent_check(root, state)
                else:
                    plan_check(root, state)
                result = {"ok": True, "phase": state["phase"]}
            else:
                result = {path: allowed(root, state, path) for path in args.paths}
                print(json.dumps(result, indent=2))
                return 0 if all(result.values()) else 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (Error, OSError, ValueError) as exc:
        print(f"AIDLC: {exc}", file=sys.stderr)
        sys.exit(1)
