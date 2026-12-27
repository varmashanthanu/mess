"""Human prompt gate adapter. Never invoke this from an agent shell to approve."""

import re
import sys

from lib import (
    Error,
    active,
    doc_hash,
    feature_dir,
    hook_payload,
    intent_check,
    load_state,
    locked,
    now,
    plan_check,
    record_seen,
    root_at,
    save_state,
    sync,
    write,
)

PHRASE = re.compile(
    r"(?:(APPROVE INTENT|APPROVE PLAN|APPROVE DELIVERY|AIDLC PAUSE|EXTEND REVIEW) "
    r"([a-z0-9]+(?:-[a-z0-9]+)*))( WITH OPEN FINDINGS)?"
)


def handle(root, payload):
    if payload.get("agent_id") or payload.get("agent_type"):
        return  # Subagents cannot attest liveness or approve.
    prompt = payload.get("prompt")
    if not isinstance(prompt, str):
        raise Error("Missing prompt string")
    record_seen(root, payload)
    match = PHRASE.fullmatch(prompt)
    if not match:
        return
    action, feature, override = match.groups()
    if override and action != "APPROVE DELIVERY":
        raise Error("WITH OPEN FINDINGS is only valid for delivery")
    if feature != active(root):
        raise Error("Approval must name the active feature")
    state = sync(root, load_state(root, feature))
    if payload["session_id"] != state["session_id"]:
        raise Error(
            "Resume this feature with gate.py start before approving in another session"
        )
    directory = feature_dir(root, feature)
    if action == "AIDLC PAUSE":
        state["paused_at"] = now()
        save_state(root, state)
        write(root / ".aidlc/work/.active.json", {"id": None})
        return
    if action == "EXTEND REVIEW":
        if state["phase"] != "EXECUTE":
            raise Error("Review extension requires EXECUTE")
        state["review_extensions"] += 1
        state.setdefault("events", []).append(
            {"action": action, "at": now(), "by": payload["session_id"]}
        )
    elif action == "APPROVE DELIVERY":
        from evidence import reviewed
        from lib import config

        if not config(root).get("delivery_enabled"):
            raise Error("Delivery is disabled")
        bound, _, review = reviewed(root, state, full=True, override=bool(override))
        state["approvals"]["delivery"] = {
            **bound,
            "by": f"human-prompt:{payload['session_id']}",
            "at": now(),
            "session_id": payload["session_id"],
            "turn_id": payload["turn_id"],
            "override": bool(override),
            "review_round": review["round"],
            "review_hash": doc_hash(directory / "review.json"),
            "open_findings": review["findings"] if override else [],
        }
    else:
        gate = "intent" if action == "APPROVE INTENT" else "plan"
        if gate == "intent":
            intent_check(root, state)
            state["approvals"].clear()
        else:
            if state["phase"] not in ["PLAN", "EXECUTE"]:
                raise Error("Approve the current intent before the plan")
            plan_check(root, state)
            state["approvals"].pop("delivery", None)
        state["approvals"][gate] = {
            "by": f"human-prompt:{payload['session_id']}",
            "at": now(),
            "session_id": payload["session_id"],
            "turn_id": payload["turn_id"],
            "sha256": doc_hash(directory / f"{gate}.md"),
        }
        state["phase"] = "PLAN" if gate == "intent" else "EXECUTE"
    save_state(root, state)


if __name__ == "__main__":
    try:
        payload = hook_payload("UserPromptSubmit")
        root = root_at(payload["cwd"])
        with locked(root):
            handle(root, payload)
    except (Error, OSError, ValueError, KeyError, TypeError) as exc:
        print(f"AIDLC: {exc}", file=sys.stderr)
        sys.exit(2)
