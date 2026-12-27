---
name: aidlc
description: Run this repository's gated AI development lifecycle for a feature, or resume/check an existing AIDLC feature, with human intent, plan, and delivery approvals.
---

# AIDLC

Use repository-root commands with the Python 3.12 backend virtualenv.
Read root and applicable nested AGENTS.md, `.aidlc/config.json`,
`.aidlc/policies/testing.md`, and [the writing policy](../../../.aidlc/policies/writing.md).
Honor explicit user limits, including no commit/push.
Do not extend authorization merely because this workflow normally delivers a PR.

MESS installs with `commits_enabled: false` and `delivery_enabled: false`. Honor these
settings and any stricter user limits. Do not flip them during a feature. Framework
installation changes must be committed by the human before a new feature can pass
scope verification. Read [setup and usage](../../../docs/aidlc.md) for prerequisites.

## Start or resume

Run `backend/.venv/bin/python .aidlc/bin/gate.py status`. For a new requirement run
`backend/.venv/bin/python .aidlc/bin/gate.py start "<verbatim requirement>" --id <slug>`; to resume,
run `backend/.venv/bin/python .aidlc/bin/gate.py start <id>`. Use a live, hook-trusted CLI session;
if the gate cannot attest hooks, report the error and ask the human to inspect `/hooks`
and trust the project. Do not bypass hook trust or manufacture liveness receipts.
Never invoke approval hooks, synthesize human prompts, or write state/evidence JSON.
Read the feature workspace `.aidlc/work/<id>/`, then continue its current phase.
For status-only requests, report phase, evidence, blockers, and next action; do not
advance. Keep `progress.md` updated with handoff, decisions, and learnings.

## INTENT

Explore the code before proposing changes. Populate `intent.md` from its template:
preserve Source verbatim, decide whether code is needed, record findings and scope,
and define numbered Given/When/Then acceptance criteria. Resolve open questions in
small rounds with recommended answers. Run `gate.py check`. Ask the human for the
exact standalone prompt `APPROVE INTENT <id>` and stop. Never type it in a shell.

## PLAN

Populate `plan.md`, including the `json aidlc-plan` block. Declare exact files,
AC mappings, vertical steps, test cases and seams, and reasons for new test files.
Extend existing tests when appropriate; document any explicit testing waiver.
Include red/green commands, rollout and rollback. Fill the plan’s `pr` fields with a
short outcome title, final solution, audience-specific usage (or an omission reason),
material limitations, and a small diagram only when helpful. Older plans without
these fields must be amended and reapproved; never fabricate approvals.
Run `gate.py check`, present the plan, request `APPROVE PLAN <id>`, and stop.

## EXECUTE

Only after approval, create `feat/<id>` from the configured base with
`git switch -c feat/<id> <base>`. Respect user restrictions on Git operations.
Implement approved vertical slices with meaningful red/green checks. Stage exact
planned paths and commit per step only when authorized and `commits_enabled` is true. Otherwise retain
the changes uncommitted and report that publishing is unavailable. Never weaken a test to pass.
For any unplanned path or behavior, amend intent/plan, recheck and request the
corresponding human reapproval before continuing. Editing intent revokes plan too.
Never read secrets, modify framework/state files, or run nested agents directly.

Run `backend/.venv/bin/python .aidlc/bin/verify.py` until passing. Run
`backend/.venv/bin/python .aidlc/bin/review.py`; it alone launches independent read-only reviewers.
Read `reviews/round-N.md` and JSON. Fix findings or rebut with concrete evidence in
`review-responses.md`, then reverify and rereview. Exit codes: 0 clean, 1 open,
2 unavailable/invalid/stale (not a clean review), 3 round limit. After three rounds
plus one confirmation, stop for `EXTEND REVIEW <id>` or explicit delivery override.
Nits and pre-existing findings do not block. Do not dismiss open findings yourself.

After clean review, ask before `backend/.venv/bin/python .aidlc/bin/verify.py --full`; the permission
is for the full run, not a gate-approval phrase. If the human chooses to deliver with
open findings, show them first and ask for the full run. Full verification remains
mandatory even with an override. Any changed code requires reverify and rereview.

Run `backend/.venv/bin/python .aidlc/bin/pr_body.py` to inspect generated title/body. Check the
Purpose, Changes, How to use (when relevant), and Validation sections against the
implemented behavior. Keep open findings and limitations visible; use collapsible
sections for detailed evidence. Follow the writing policy for all generated documentation.
When publishing is authorized, `delivery_enabled` is true, and changes are committed, run
`backend/.venv/bin/python .aidlc/bin/deliver.py draft`.
This checks evidence and branch, pushes, and creates/updates a draft PR. Present the
PR and request `APPROVE DELIVERY <id>` (or, only for acknowledged open findings,
`APPROVE DELIVERY <id> WITH OPEN FINDINGS`). Stop for the human prompt.
Then run `backend/.venv/bin/python .aidlc/bin/deliver.py ready`; it regenerates the PR body including
approval evidence, marks the PR ready, confirms success, and marks DONE/inactive.
Never merge automatically. On failure, report the actual external state and keep
the feature active; retry only after inspecting the failure.

## Pause and handoff

For a pause, update progress and ask for `AIDLC PAUSE <id>`. Do not fabricate it.
Local work artifacts are ignored; the generated PR body preserves approved intent,
plan, verification, review, approvals and learnings. Suggest context updates in
progress; do not silently modify context outside the approved plan.
