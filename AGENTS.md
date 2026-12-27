# MESS

Freight brokerage and dispatch platform for Senegal: Django/DRF and PostgreSQL,
Angular, Celery/Redis, and Channels. Code and manifests are authoritative.

## Context map

| Area | Guide |
| --- | --- |
| Backend | [backend/AGENTS.md](backend/AGENTS.md) |
| Django configuration | [backend/config/AGENTS.md](backend/config/AGENTS.md) |
| Shared backend | [backend/core/AGENTS.md](backend/core/AGENTS.md) |
| Accounts | [backend/apps/accounts/AGENTS.md](backend/apps/accounts/AGENTS.md) |
| Fleet | [backend/apps/fleet/AGENTS.md](backend/apps/fleet/AGENTS.md) |
| Orders | [backend/apps/orders/AGENTS.md](backend/apps/orders/AGENTS.md) |
| Payments | [backend/apps/payments/AGENTS.md](backend/apps/payments/AGENTS.md) |
| Messaging | [backend/apps/messaging/AGENTS.md](backend/apps/messaging/AGENTS.md) |
| Notifications | [backend/apps/notifications/AGENTS.md](backend/apps/notifications/AGENTS.md) |
| Tracking | [backend/apps/tracking/AGENTS.md](backend/apps/tracking/AGENTS.md) |
| Angular | [frontend/AGENTS.md](frontend/AGENTS.md) |
| Angular core | [frontend/src/app/core/AGENTS.md](frontend/src/app/core/AGENTS.md) |
| Shared UI | [frontend/src/app/shared/AGENTS.md](frontend/src/app/shared/AGENTS.md) |

## Working rules

Preserve role permissions, workspace/ownership scoping, order transitions, and API
contracts. Use [testing policy](.aidlc/policies/testing.md) and
[writing policy](.aidlc/policies/writing.md). Never read or expose secret files.
Use the trusted local test runner to load environment values. Report baseline
failures rather than weakening tests. Setup and limitations: [AI-DLC](docs/aidlc.md).

## Local environment

For `$dev-onboard` or local environment setup, execute
[the shared onboarding skill](.agents/skills/dev-onboard/SKILL.md).
Claude `/dev-onboard` uses the same procedure. The
[new engineer guide](docs/engineering-onboarding.md) contains the manual steps.
Setup runs installations and readiness checks; `status` is read-only.

## AI-DLC

Use [the shared skill](.agents/skills/aidlc/SKILL.md) for `$aidlc` or the gated
feature workflow. Claude `/aidlc` loads the same procedure. Exact standalone human
prompts approve intent, plan, and delivery; never invoke approval hooks yourself,
fabricate events, or edit generated state/evidence. Start requires live hooks.
Framework maintenance requires an inactive flow. Planned document changes invalidate
approvals; request reapproval before further code edits.

Only the trusted review runner launches isolated read-only review processes.
Do not launch nested sessions or bypass guards. Respect explicit restrictions on
commits and publishing. This installation disables both in `.aidlc/config.json`.
Use checked delivery operations only after separate authorization and valid evidence;
never auto-merge. Hooks are workflow guardrails, not an operating-system sandbox.
