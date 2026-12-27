Build "AIDLC Lite" in this repository: a gated, test-first workflow that takes a plain-text feature
requirement and drives it to a draft GitHub PR. The human approves at three gates; hooks enforce them.
The repository is Django + PostgreSQL (backend) and Angular (frontend), hosted on GitHub. Developers use
the Codex CLI.

Work in stages. Stage 1 is read-only. Stop at the end of every stage, show what you did and the proof,
and wait for my go-ahead. Do not commit, push or create branches while building this; I will commit.

======================================================================================================
WHAT IT DOES (the user's view)
======================================================================================================

  $aidlc "Admins can archive a project; archived projects are hidden from the project list"
  $aidlc <feature-id>                      resume a feature in progress

Phases, each followed by a gate the HUMAN types as their entire prompt:

| Phase   | Output                                                   | Gate phrase                     |
|---------|----------------------------------------------------------|---------------------------------|
| INTENT  | intent.md: problem, acceptance criteria AC1..n, scope,   | APPROVE INTENT <id>             |
|         | codebase findings, open questions with recommendations   |                                 |
| PLAN    | plan.md: ordered steps, exact files, tests mapped to ACs | APPROVE PLAN <id>               |
| EXECUTE | code + tests, red/green per step, a local commit per     | APPROVE DELIVERY <id>           |
|         | step, verify loop, review loop, draft PR                 |                                 |
| DONE    | PR marked ready (`gh pr ready`), feature inactive        | -                               |

Other human phrases: `AIDLC PAUSE <id>` (deactivate so other work can proceed), `EXTEND REVIEW <id>`
(grant more review rounds after the limit), `APPROVE DELIVERY <id> WITH OPEN FINDINGS` (explicit override,
recorded in the PR).

<id> is a short slug the agent proposes from the requirement (e.g. `archive-projects`); the branch is
`feat/<id>` from the configured base branch.

======================================================================================================
DESIGN RULES (keep these; they are what make the gates real)
======================================================================================================

1. Approvals come only from the human's prompt. A Codex `UserPromptSubmit` hook (approve_hook.py) is
   the only code that writes an approval. It matches the whole prompt exactly, checks the gate's
   preconditions, and records {by, at, sha256 of the approved document} in state.json. Nothing the agent
   can run (gate.py included) can approve. Ignore prompts from subagents.
2. Approvals bind to content. Editing intent.md after APPROVE INTENT, or plan.md after APPROVE PLAN,
   invalidates that approval and blocks code edits until the human approves again. APPROVE DELIVERY binds
   to a fingerprint of the current diff (merge-base + diff hash): it is refused unless the last verify
   passed AND the last review round was clean on that exact fingerprint.
3. A guard enforces the phase. A Codex `PreToolUse` hook (guard.py) on `apply_patch` (every file in the
   patch) and on shell commands:
   - framework files (.aidlc/bin, .aidlc/config.json, templates, policies, review prompts, hooks config)
     and state files (state.json, verify.json, reviews/) are never writable by the agent;
   - the feature's own workspace docs (.aidlc/work/<id>/*.md) are always writable;
   - code edits are allowed only in EXECUTE, only while plan.md matches its approved hash, and only for
     paths in the plan's machine-readable block (plus config `always_allowed`);
   - `git commit` only in EXECUTE; `git push` and `gh pr create --draft` only in EXECUTE; a non-draft PR,
     `gh pr ready` and `gh pr merge` only after APPROVE DELIVERY;
   - secret files (.env, .env.*, *.pem, *.key, id_rsa*; not *.example) are never read, searched or edited,
     feature active or not;
   - the agent may not start another `codex`/`claude` session from its shell while a feature is active
     (that session's prompts would look like the human's);
   - shell checks are heuristic: read-only commands (cat, grep, rg, ls, git log/diff/show/status) pass;
     verify re-checks the final diff against the plan, so a shell write outside the plan still fails.
   - The guard applies only while a feature is active (config `enforce_only_when_active: true`), so the
     framework itself can be maintained when no feature is running.
4. Hooks must be proven live. Each hook records that it ran in .aidlc/work/.hooks-seen.json. `gate.py start`
   refuses to start a feature unless the prompt hook ran today and the guard saw that very command. An
   untrusted Codex hook (not yet approved with `/hooks`) then stops the run instead of silently removing
   the gates.
5. Verify is deterministic and owned by a script, not the agent's judgement (see VERIFY below).
6. Review is independent: a separate `codex exec` process with a fresh context and a read-only sandbox.
   The script captures its output and writes reviews/round-N.json; the agent cannot write those files.
7. State lives in .aidlc/work/<id>/ (git-ignored, local only). The PR description is the permanent record.
8. Framework scripts use the Python standard library only (Python 3.11+). diff-cover is the one dev
   dependency. No new services, databases or MCP servers.

Before writing hook code, confirm the exact Codex hook contract for the installed Codex CLI version
(`codex --version`, its docs): event names, the stdin JSON fields (tool name, patch text, shell command,
prompt, session id, subagent marker), and how a hook blocks (exit code or JSON `decision`). Tell me what
you found. Do not guess the payload shape.

======================================================================================================
VERIFY (verify.py; writes .aidlc/work/<id>/verify.json)
======================================================================================================

Checks, in order. Any failure fails the run.
1. Scope: every file changed vs the merge-base with the base branch is listed in the approved plan.
   A planned test file the diff never touched is a warning.
2. Commands from config, each with `when` globs (backend files vs frontend/**). Commands sharing a `when`
   form a lane that runs in order; lanes run in parallel. A failed `blocks_area` command skips the rest
   of its lane. Placeholders: {changed_files}, {changed_source_files}, {changed_test_files}, {test_dirs},
   {base}. Default commands to propose (adjust to what this repo actually has and enforces):
   - backend_db_ready: Django can connect to the LOCAL Postgres (blocks the lane; refuse a non-local host);
   - backend_check: `manage.py check` and `manage.py makemigrations --check --dry-run`;
   - backend_lint: `ruff check` and `ruff format --check` on changed .py files only;
   - backend_test: one entry script (e.g. scripts/test_backend.sh) that loads the env file itself
     (`python -m dotenv -f "$ENV_FILE" run --no-override`, because hooks don't load the shell profile),
     runs pytest + pytest-django with coverage to a fixed, git-ignored Cobertura XML path, and passes
     extra args through so the same script runs a targeted subset;
   - frontend_format: `prettier --check` on changed frontend files only;
   - frontend_lint: eslint on changed files, only if eslint is enforced and clean today;
   - frontend_types: `tsc --noEmit -p` the app tsconfig;
   - frontend_test: Angular unit tests headless, single run, with coverage writing lcov.info.
3. Coverage: changed source lines must be >= `coverage_threshold` (default 90) using diff-cover across
   both reports. Rewrite report paths to repo-relative first (lcov from Angular is relative to frontend/,
   so each report has a `path_prefix`). A changed source file of a measured extension (.py, .ts) that
   appears in no report is a failure, not a pass. Delete old reports before running so stale data can't
   pass. `coverage_exclude` skips migrations, settings, tests, *.spec.ts, *.module.ts, environments,
   main.ts, admin.py, urls.py and similar wiring.
4. Context docs: no AGENTS.md (or files in `context_files`) references a path this diff deleted or renamed.
5. Known failures: a test command with a `junit` report passes when every failure is listed in config
   `known_failures` ({test, reason, expires}) and not expired.

Targeted vs full: by default each run tests only the test directories next to changed code (the nearest
`tests/` or `tests.py` above each changed backend file; spec files next to changed frontend files).
Delivery needs one passing full run on the feature; after the review is clean the agent ASKS me before
running `verify.py --full`.

Reuse: verify.json records the diff fingerprint and a hash of the config. A later run on the same
fingerprint and config reuses the passing results and re-checks only scope.

======================================================================================================
REVIEW (review.py; writes .aidlc/work/<id>/reviews/round-N.{json,md})
======================================================================================================

- Reviewers come from config `review.reviewers`: a list of {name, axes, command}. Default: one reviewer,
  `codex exec` with a read-only sandbox and `--output-schema .aidlc/review/schema.json`, covering axes
  spec (every AC implemented and proven by a test that would fail without it), correctness, tests
  (the testing policy) and standards (AGENTS.md rules). Several reviewers run in parallel.
- The reviewer gets the approved intent, the approved plan, the diff vs merge-base, the AGENTS.md files
  along the changed paths, the testing policy, and the open findings plus the implementer's responses
  from earlier rounds. It is told that lint, types, tests and coverage already passed.
- Findings: severity blocking | should-fix | nit (max 3 nits, never blocking). Each blocking/should-fix
  finding needs evidence (path:line, rule or AC) and, for behaviour bugs, a concrete failure scenario.
  One finding per class of mistake, with `also_at` locations. Problems in unchanged code go to
  `pre_existing` and never block. For every prior finding the reviewer returns resolved | withdrawn |
  still-open.
- Loop: the agent fixes a finding or rebuts it in review-responses.md, re-runs verify, then review.
  Clean = no open blocking/should-fix findings on the current fingerprint. After `review.max_rounds`
  (default 3) plus one confirmation round, the human decides (EXTEND REVIEW or override at delivery).
- Exit codes: 0 clean, 1 open findings, 2 cannot run, 3 limit reached.

======================================================================================================
PR (pr_body.py)
======================================================================================================

Generate the PR description from state, not from the agent's prose: summary and problem, an
AC -> implementation -> test table, the plan steps, verify and coverage results, the review outcome
(rounds, any findings overridden at delivery), and the approvals (who, when). The intent and plan go in
collapsible <details> blocks. Title: `<id>: <summary>`. At the delivery request the agent pushes
`feat/<id>` and runs `gh pr create --draft` with this body; after APPROVE DELIVERY it regenerates the
body and runs `gh pr ready`.

======================================================================================================
CONTEXT AND FORMATTING
======================================================================================================

- A `PostToolUse` hook (format_hook.py) formats each file the agent edits: `ruff format` + `ruff check
  --fix --select I` for .py, `prettier --write` for frontend .ts/.html/.scss. It never blocks.
- Context map: a short root AGENTS.md (one-paragraph overview; a table of area -> path -> its AGENTS.md;
  global rules; the AIDLC section), plus one AGENTS.md per area (backend project, each significant Django
  app, the Angular app and its main feature folders). Each under ~60 lines: where things live, the exact
  test command, conventions with two or more examples in the code, rules every change must follow
  (permissions, tenant/user scoping of querysets, serializer and API conventions, Angular service/state
  patterns). Every path cited must exist. Unknowns become `TODO(owner): ...`, never guesses. Code is the
  truth; the map tells you where to look.
- While a feature is active, the agent edits a context doc only if the plan lists it. Other learnings go
  to progress.md `## Learnings` and appear in the PR as suggested context updates.

======================================================================================================
FILES TO CREATE (propose changes to this list in Stage 1)
======================================================================================================

.aidlc/config.json            base_branch, commands, coverage settings, review, context_files,
                              always_allowed, known_failures, secret globs, enforce_only_when_active
.aidlc/.gitignore             work/, __pycache__/
.aidlc/bin/lib.py             config, state, active feature, git helpers, plan parsing, fingerprint
.aidlc/bin/gate.py            start "<text>" | start <id> | status | check | allowed  (cannot approve)
.aidlc/bin/approve_hook.py    UserPromptSubmit: the gate phrases above
.aidlc/bin/guard.py           PreToolUse: the guard rules above
.aidlc/bin/format_hook.py     PostToolUse: formatter
.aidlc/bin/verify.py
.aidlc/bin/review.py
.aidlc/bin/pr_body.py
.aidlc/templates/intent.md    sections: Source (the requirement text, verbatim), Problem, Does this need
                              code? (already built? config instead?), Acceptance criteria (Given/When/
                              Then, AC1..n), Scope in/out, Codebase findings (path:line, closest existing
                              feature to copy), Assumptions, Open questions ([OPEN]/[RESOLVED], each with a
                              recommended answer; approval refused while any [OPEN] remains), Risks
.aidlc/templates/plan.md      sections: Approach (change / unchanged / rejected), Steps, Test strategy
                              (seams, extended tests, new test files and why, not tested and why), Rollout
                              (migrations and reversibility, API contract backend<->frontend, permissions,
                              rollback), Plan amendments, and a fenced ```json aidlc-plan block:
                              {"steps":[{"id":"S1","title":"","files":["..."]}],
                               "files":[{"path":"","serves":["AC1"]} or {"path":"","why":""}],
                               "tests":[{"path":"","new":false,"why_new_file":"",
                                         "cases":[{"name":"","covers":["AC1"],"seam":""}]}]}
                              gate.py check fails if any AC has no covering test case and no waiver.
.aidlc/policies/testing.md    see TESTING POLICY below
.aidlc/review/prompt.md       reviewer prompt (rules from the REVIEW section)
.aidlc/review/schema.json     reviewer output JSON schema
.aidlc/tests/                 pytest tests for the framework: guard decisions per phase, approval
                              binding and invalidation, verify scope check, coverage path rewriting
.agents/skills/aidlc/SKILL.md the procedure (below)
.codex/hooks.json             registers the three hooks with paths from `git rev-parse --show-toplevel`
AGENTS.md                     root context + AIDLC section
scripts/test_backend.sh       only if the backend test run needs more than a bare pytest call

That is about 20 files. If your design needs materially more, stop and propose a simpler one.

======================================================================================================
THE SKILL (.agents/skills/aidlc/SKILL.md)
======================================================================================================

Write it as the agent's procedure, short imperative sections:
- Phase 0: `gate.py start` (new or resume); read `gate.py status`; on resume, continue from the files.
- INTENT: explore the code first (read-only), fill intent.md, ask open questions in dependency-ordered
  rounds with recommended answers, run `gate.py check`, then ask for `APPROVE INTENT <id>`. Never type or
  suggest that you approved; suggest the phrase and stop.
- PLAN: fill plan.md and its JSON block; extend existing tests before new files; name the seam for each
  test; `gate.py check`; ask for `APPROVE PLAN <id>`.
- EXECUTE: create `feat/<id>`; per step, one failing test, then the code that passes it, then the next
  (vertical slices); commit per step; `verify.py` until green; `review.py` loop until clean; ask before
  `verify.py --full`; push, open the draft PR with pr_body.py output; ask for `APPROVE DELIVERY <id>`.
- Amendment vs decision: a new file, a changed AC, a different approach or a weakened test is a plan
  amendment (edit plan.md, record it under Plan amendments, ask for APPROVE PLAN again). Implementation
  choices inside planned files go to progress.md `## Decisions`.
- Never delete, skip or loosen a failing test to get green; raise it as an amendment.
- Never read or write secret files; ask the human for the value.
- progress.md keeps a `## Handoff` (next step, state) so a fresh session can resume.

======================================================================================================
TESTING POLICY (.aidlc/policies/testing.md; carry these rules over, adapted to pytest and Angular)
======================================================================================================

- Coverage of changed lines >= 90% is the floor. The goal: each AC is proven by a test that would fail
  if the behaviour broke.
- Before writing a test, find and read the existing tests for that code. Prefer: update an existing test
  whose expectation legitimately changes > add a case to an existing file > new file (plan says why).
  Reuse existing fixtures and factories; no parallel helpers.
- Write a test for: each AC; each branch added (error, empty, permission, boundary); contracts other code
  depends on (API response shape).
- Don't write a test that re-tests covered behaviour, asserts framework behaviour, exists only for
  coverage of wiring, mocks the unit under test, or asserts implementation details.
- Test through seams: an API endpoint (DRF APIClient), a service function, a component as the user sees
  it (roles, labels, visible text). Not private helpers.
- Expected values come from an independent source (a literal, a worked example, the AC), never recomputed
  the way the code computes them.
- Deterministic: no real time, network or randomness. Flat pytest functions, plain asserts, parametrize
  related cases; database tests run against local Postgres only.

======================================================================================================
STAGES
======================================================================================================

Stage 1 (read-only). Survey the repo and report, with paths and the exact commands you ran:
  - layout (manage.py, settings module, apps; angular.json, projects, Angular and Node versions);
  - default branch and PR flow; CI workflows and what each runs;
  - how backend tests run today (pytest-django? database setup? env loading?), how long, what fails on
    the main branch; how frontend tests run headless and where lcov lands;
  - which linters/formatters exist, which are enforced, and whether main is clean against each;
  - generated files that are not git-ignored; secret files (do not open them);
  - existing AGENTS.md / CLAUDE.md / contributor docs and their accuracy;
  - the Codex hook contract for this Codex version (see DESIGN RULES).
  Then propose: the final file list, the config commands, anything in this spec that doesn't fit the
  repo and what you'd do instead. Wait.
Stage 2. lib.py, gate.py, approve_hook.py, guard.py, .codex/hooks.json, templates, and their tests.
  Prove it: run the framework tests; then, with hooks trusted, show that an edit outside the plan is
  blocked, that an approval phrase typed by me is recorded, and that editing plan.md afterwards revokes it.
Stage 3. verify.py, format_hook.py, testing policy, config commands (and scripts/test_backend.sh if
  needed). Prove it on a throwaway diff touching one backend and one frontend file: both lanes run in
  parallel, coverage maps both reports, and `git status` is clean afterwards apart from the diff itself.
Stage 4. review.py, review prompt and schema, pr_body.py, SKILL.md, AIDLC section of AGENTS.md. Prove
  review.py on the same throwaway diff and show the generated PR body (don't create the PR).
Stage 5. The context map: root AGENTS.md and per-area AGENTS.md files. Show the area list first; run a
  dead-reference check at the end (0 dead references).
Stage 6. I will run a small real feature through `$aidlc "..."`. Be ready to fix what it surfaces.

Out of scope: issue-tracker integration, a separate bug track, an express mode, mid-plan checkpoints,
cross-repo changes, worktrees, automated PR-comment replies, attachments, test baselines and document
review. Keep the code small enough that one engineer can read all of it in an afternoon.
