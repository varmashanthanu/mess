---
name: dev-onboard
description: Install or diagnose the MESS local Python, Node, Angular, Docker, and test environment, then check development readiness.
---

Read and execute the shared procedure at `.agents/skills/dev-onboard/SKILL.md`
from the repository root. `/dev-onboard` performs setup; `/dev-onboard status`
only inspects. Treat `$ARGUMENTS` as user requirements, never shell syntax.
Follow the same runbook as Codex's `$dev-onboard`, including approval boundaries,
existing-install reuse, readiness checks, and the final handoff. Do not stop after
presenting instructions when setup was requested. Respect Claude's tool permission
prompts and project trust; never bypass hooks or approve trust for the human.
