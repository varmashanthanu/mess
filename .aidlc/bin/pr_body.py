"""Generate PR title/body from structured plan and recorded evidence."""

import html
import json
import re
import sys

from evidence import reviewed
from lib import (
    Error,
    doc_hash,
    feature_dir,
    load_state,
    locked,
    plan_check,
    read,
    root_at,
    section,
    sync,
)


def cell(value):
    return str(value).replace("|", "\\|").replace("\n", "<br>")


def code_block(code, language):
    fence = "`" * max(3, 1 + max((len(m) for m in re.findall(r"`+", code)), default=0))
    return [fence + language, code, fence]


def overview(state, intent, pr, verification, review):
    lines = ["## Purpose", section(intent, "Problem"), "", "## Changes", pr["changes"]]
    if pr["usage"]:
        lines += ["", "## How to use"]
        for item in pr["usage"]:
            lines += ["", "### " + item["audience"].capitalize()]
            if item["prerequisites"]:
                lines += ["", "Prerequisites:", ""] + [
                    "- " + p for p in item["prerequisites"]
                ]
            lines += [""] + [f"{i}. {step}" for i, step in enumerate(item["steps"], 1)]
            if item.get("example") is not None:
                lines += [""] + code_block(
                    item["example"]["code"], item["example"]["language"]
                )
            lines += ["", "Expected result: " + item["expected_result"]]
    if pr.get("diagram"):
        diagram = pr["diagram"]
        lines += ["", "### Flow", "", diagram["explanation"], ""] + code_block(
            diagram["mermaid"], "mermaid"
        )
    lines += [
        "",
        "## Validation",
        f"Verification: {verification['status']}; mode: {'full' if verification['full'] else 'targeted'}.",
    ]
    commands = verification["commands"]
    counts = {
        status: sum(c["status"] == status for c in commands)
        for status in ("passed", "failed", "skipped")
    }
    lines += [
        f"Recorded commands: {counts['passed']} passed, {counts['failed']} failed, {counts['skipped']} skipped."
    ]
    coverage = verification.get("coverage", {})
    percentage = coverage.get("summary", {}).get("total_percent_covered")
    if percentage is not None:
        lines += [f"Changed-line coverage: {percentage}%."]
    else:
        lines += [
            "Coverage: "
            + coverage.get("reason", coverage.get("status", "not recorded"))
            + "."
        ]
    lines += [f"Independent review: {review['status']} (round {review['round']})."]
    limits = list(pr["limitations"])
    if not verification["full"]:
        limits.append(
            "Full verification has not been recorded for this change; delivery is not yet eligible."
        )
    limits.extend(verification.get("warnings", []))
    for command in commands:
        if command["status"] == "skipped":
            limits.append(f"Skipped command: {command.get('name', 'unnamed')}.")
        for failure in command.get("known_failures", []):
            limits.append(
                "Accepted known failure: " + json.dumps(failure, sort_keys=True)
            )
    if limits:
        lines += ["", "### Limitations", ""] + ["- " + value for value in limits]
    if review["findings"]:
        lines += ["", "### Current review findings", ""]
        for finding in review["findings"]:
            lines.append(
                f"- {finding['reviewer']}/{finding['id']} [{finding['severity']}; pre-existing={finding['pre_existing']}]: {finding['title']} ({finding['path']}:{finding['line']}). {finding['evidence']} Rule: {finding['rule']}. Scenario: {finding['scenario']}"
            )
    lines += ["", f"Feature: `{state['id']}`."]
    if not pr["usage"]:
        lines += ["", "Usage omitted: " + pr["usage_omission_reason"]]
    return lines


def generate(root, state):
    bound, verification, review = reviewed(root, state, override=True)
    directory = feature_dir(root, state["id"])
    plan = plan_check(root, state)
    intent = (directory / "intent.md").read_text()
    plan_text = (directory / "plan.md").read_text()
    pr = plan["pr"]
    title = pr["title"]
    delivery = state["approvals"].get("delivery", {})
    current_delivery = all(
        delivery.get(k) == v for k, v in bound.items()
    ) and delivery.get("review_hash") == doc_hash(directory / "review.json")
    delivery_status = (
        ("approved with open findings" if delivery.get("override") else "approved")
        if current_delivery
        else "awaiting human approval"
    )
    lines = overview(state, intent, pr, verification, review)
    lines += ["", "Delivery: " + delivery_status + "."]
    lines += [
        "",
        "<details><summary>Acceptance criteria and plan steps</summary>",
        "",
        "## Acceptance criteria → implementation → tests",
        "| AC | Implementation | Planned tests / waiver |",
        "| --- | --- | --- |",
    ]
    from lib import intent_check

    for ac in sorted(intent_check(root, state)):
        files = [item["path"] for item in plan["files"] if ac in item.get("serves", [])]
        tests = [
            f"{t['path']}: {c['name']} ({c['seam']})"
            for t in plan["tests"]
            for c in t["cases"]
            if ac in c["covers"]
        ]
        tests += [
            "Waiver: " + w["reason"] for w in plan.get("waivers", []) if w["ac"] == ac
        ]
        lines.append(f"| {ac} | {cell('; '.join(files))} | {cell('; '.join(tests))} |")
    lines += [
        "",
        "Test names above describe approved coverage intent; command results below are execution evidence.",
        "",
        "## Planned steps",
    ]
    lines += [
        f"- {s['id']}: {s['title']} — {', '.join(s['files'])}" for s in plan["steps"]
    ]
    lines += [
        "",
        "</details>",
        "",
        "<details><summary>Verification evidence</summary>",
        "",
        "## Verification",
        f"Status: {verification['status']}; mode: {'full' if verification['full'] else 'targeted'}; recorded: {verification['at']}.",
        f"Merge base: `{bound['fingerprint']['merge_base']}`; diff SHA-256: `{bound['fingerprint']['sha256']}`.",
        "",
        "| Command | Status | Evidence |",
        "| --- | --- | --- |",
    ]
    for command in verification["commands"]:
        lines.append(
            f"| {cell(command.get('name', 'command'))} | {cell(command['status'])} | {cell(json.dumps(command, sort_keys=True))} |"
        )
    lines += [
        "",
        "Coverage evidence:",
        "```json",
        json.dumps(verification.get("coverage", {}), sort_keys=True, indent=2),
        "```",
        "",
        "</details>",
        "",
        "<details><summary>Review and approvals</summary>",
        "",
        "## Independent review",
        f"Round {review['round']}: {review['status']}.",
    ]
    for finding in review["findings"]:
        lines.append(
            f"- {finding['reviewer']}/{finding['id']} [{finding['severity']}; pre-existing={finding['pre_existing']}]: {finding['title']} ({finding['path']}:{finding['line']}). {finding['evidence']} Rule: {finding['rule']}. Scenario: {finding['scenario']}"
        )
    for reviewer in review["reviewers"]:
        lines.append(f"- {reviewer['name']}: {reviewer['summary']}")
        for item in reviewer["dispositions"]:
            lines.append(f"  - {item['id']}: {item['status']} — {item['reason']}")
    rounds = sorted(
        (directory / "reviews").glob("round-*.json"),
        key=lambda path: int(path.stem.split("-")[-1]),
    )
    if rounds:
        lines += ["", "### Review history"]
        for path in rounds:
            recorded = read(path)
            lines.append(
                f"- Round {recorded['round']}: {recorded['status']} at {recorded['at']} (diff `{recorded['fingerprint']['sha256']}`)."
            )
            for reviewer in recorded["reviewers"]:
                for item in reviewer["dispositions"]:
                    lines.append(
                        f"  - {reviewer['name']}/{item['id']}: {item['status']} — {item['reason']}"
                    )
    lines += ["", "## Approval history"]
    for key in ("intent", "plan", "delivery"):
        approval = state["approvals"].get(key)
        if approval and (key != "delivery" or current_delivery):
            lines.append(
                f"- {key}: {approval['by']} at {approval['at']} (turn {approval['turn_id']})."
            )
    lines += ["", "</details>"]
    for label, text in [("Approved intent", intent), ("Approved plan", plan_text)]:
        lines += [
            "",
            f"<details><summary>{label}</summary>",
            "",
            "<pre>" + html.escape(text) + "</pre>",
            "",
            "</details>",
        ]
    progress = directory / "progress.md"
    lines += [
        "",
        "<details><summary>Handoff, learnings, and suggested context updates</summary>",
        "",
        "<pre>"
        + html.escape(progress.read_text() if progress.exists() else "None recorded.")
        + "</pre>",
        "",
        "</details>",
    ]
    formatted = []
    for index, line in enumerate(lines):
        formatted.append(line)
        if line.startswith("#") and index + 1 < len(lines) and lines[index + 1]:
            formatted.append("")
    body = "\n".join(formatted) + "\n"
    (directory / "pr-title.txt").write_text(title + "\n")
    (directory / "pr-body.md").write_text(body)
    return title, body


if __name__ == "__main__":
    try:
        root = root_at()
        with locked(root):
            state = sync(root, load_state(root))
            title, body = generate(root, state)
        print(title + "\n\n" + body)
    except (Error, OSError, KeyError, ValueError) as exc:
        print(f"AIDLC PR body: {exc}", file=sys.stderr)
        sys.exit(1)
