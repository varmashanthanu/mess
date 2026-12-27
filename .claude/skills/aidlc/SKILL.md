---
name: aidlc
description: Build or resume a feature through MESS intent, plan, verification, review, and human delivery gates.
---

Read and follow the shared procedure at `.agents/skills/aidlc/SKILL.md` from the
repository root. Treat `$ARGUMENTS` as the feature requirement or existing feature
slug, never as shell syntax. Use this same procedure for `/aidlc` in Claude and
`$aidlc` in Codex; do not create a second state machine.

Claude hooks are registered in `.claude/settings.json`. Inspect `/hooks` and trust
the project before starting. Use Read/Grep/Glob for explicit safe repository paths,
Edit/Write for planned files, and direct Bash commands for the trusted runners.
Do not delegate, schedule tasks, launch nested sessions, or use Code Mode to work
around the guard. Approvals must be exact standalone human messages. If hooks lack
a prompt identifier or cannot attest liveness, stop and report the compatibility
problem; never create receipts or approval records yourself.
