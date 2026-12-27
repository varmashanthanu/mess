"""Narrow, checked draft/ready operations. Never merges a PR."""

import argparse
import json
import subprocess

from evidence import reviewed
from lib import (
    Error,
    config,
    doc_hash,
    feature_dir,
    git,
    load_state,
    locked,
    now,
    root_at,
    save_state,
    sync,
    write,
)
from pr_body import generate


def gh(root, *args):
    result = subprocess.run(["gh", *args], cwd=root, capture_output=True, text=True)
    if result.returncode:
        raise Error(result.stderr.strip() or "GitHub command failed")
    return result.stdout.strip()


def checks(root, state, ready=False):
    if not config(root).get("delivery_enabled"):
        raise Error("Delivery is disabled")
    approval = state["approvals"].get("delivery", {})
    bound, _, _ = reviewed(
        root,
        state,
        full=True,
        override=bool(approval.get("override")) if ready else True,
    )
    if ready and (
        any(approval.get(k) != v for k, v in bound.items())
        or approval.get("review_hash")
        != doc_hash(feature_dir(root, state["id"]) / "review.json")
    ):
        raise Error("Human delivery approval is missing or stale")
    if git(root, "branch", "--show-current") != state["branch"]:
        raise Error("Delivery requires the feature branch")
    if git(root, "status", "--porcelain"):
        raise Error(
            "Commit planned changes before delivery; working tree must be clean"
        )
    return bound


def pr_info(root, state):
    data = json.loads(
        gh(
            root,
            "pr",
            "view",
            state["branch"],
            "--json",
            "number,url,headRefName,headRefOid,baseRefName,isDraft,state",
        )
    )
    if (
        data["headRefName"] != state["branch"]
        or data["headRefOid"] != git(root, "rev-parse", "HEAD")
        or data["baseRefName"] != state["base_branch"]
        or data["state"] != "OPEN"
    ):
        raise Error("PR must be open and match the approved branch, HEAD, and base")
    return data


def deliver(root, action):
    # Serialize state/approval changes across external operations; recheck content too.
    with locked(root):
        state = sync(root, load_state(root))
        bound = checks(root, state, ready=action == "ready")
        directory = feature_dir(root, state["id"])
        title, _ = generate(root, state)
        if action == "draft":
            git(root, "push", "-u", "origin", state["branch"])
            existing = json.loads(
                gh(
                    root,
                    "pr",
                    "list",
                    "--head",
                    state["branch"],
                    "--base",
                    state["base_branch"],
                    "--state",
                    "open",
                    "--json",
                    "number",
                )
            )
            if not existing:
                gh(
                    root,
                    "pr",
                    "create",
                    "--draft",
                    "--base",
                    state["base_branch"],
                    "--head",
                    state["branch"],
                    "--title",
                    title,
                    "--body-file",
                    str(directory / "pr-body.md"),
                )
            info = pr_info(root, state)
            if not info["isDraft"]:
                raise Error(
                    "Existing PR is already ready; inspect it before continuing"
                )
            gh(
                root,
                "pr",
                "edit",
                str(info["number"]),
                "--title",
                title,
                "--body-file",
                str(directory / "pr-body.md"),
            )
            state["pr"] = info
            save_state(root, state)
        else:
            info = pr_info(root, state)
            gh(
                root,
                "pr",
                "edit",
                str(info["number"]),
                "--title",
                title,
                "--body-file",
                str(directory / "pr-body.md"),
            )
            if checks(root, state, ready=True) != bound:
                raise Error("Files changed during delivery")
            if info["isDraft"]:
                gh(root, "pr", "ready", str(info["number"]))
            info = pr_info(root, state)
            if info["isDraft"] or checks(root, state, ready=True) != bound:
                raise Error("PR readiness not confirmed; feature remains active")
            state.update(phase="DONE", completed_at=now(), pr=info)
            save_state(root, state)
            write(root / ".aidlc/work/.active.json", {"id": None})
        return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["draft", "ready"])
    args = parser.parse_args()
    try:
        print(json.dumps(deliver(root_at(), args.action), indent=2))
    except (Error, OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"AIDLC delivery: {exc}\n")
