"""Shared fingerprint checks for review, PR evidence, and delivery."""

import json

from lib import Error, config, digest, feature_dir, fingerprint, read
from verify import cache_valid


def binding(root, state):
    return {
        "fingerprint": fingerprint(root),
        "config_hash": digest(json.dumps(config(root), sort_keys=True).encode()),
        "approvals": {k: state["approvals"][k]["sha256"] for k in ("intent", "plan")},
    }


def verified(root, state, full=False):
    if state["phase"] != "EXECUTE":
        raise Error("Current intent and plan must be approved")
    bound = binding(root, state)
    result = read(feature_dir(root, state["id"]) / "verify.json")
    if not cache_valid(
        result, bound["fingerprint"], bound["config_hash"], bound["approvals"], full
    ):
        raise Error(
            "Run passing verification on current files/config/approvals"
            + (" with --full" if full else "")
        )
    return bound, result


def reviewed(root, state, full=False, override=False):
    bound, verification = verified(root, state, full)
    review = read(feature_dir(root, state["id"]) / "review.json")
    if any(review.get(k) != v for k, v in bound.items()) or review.get(
        "status"
    ) not in ("clean", "open"):
        raise Error("Run review on current files/config/approvals")
    if review["status"] != "clean" and not override:
        raise Error(
            "Resolve review findings or request explicit WITH OPEN FINDINGS approval"
        )
    return bound, verification, review
