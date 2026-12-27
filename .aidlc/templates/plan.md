# {{id}}

## Approach
[TODO] Describe changes, unchanged behavior, and rejected alternatives.

## Steps
[TODO] Ordered vertical slices with exact paths and red/green test commands.

## Test strategy
[TODO] Name seams, existing tests to extend, new files and reasons, and omissions.

## Rollout
[TODO] Migrations, reversibility, API contract, permissions, and rollback.

## Plan amendments
None.

## Machine-readable plan
```json aidlc-plan
{
  "steps": [{"id": "S1", "title": "[TODO]", "files": []}],
  "files": [],
  "tests": [],
  "waivers": [],
  "pr": {
    "title": "[TODO] Short outcome, at most 72 characters",
    "changes": "[TODO] Describe the final solution for the reader",
    "usage": [],
    "usage_omission_reason": "[TODO] Explain why usage is irrelevant, or supply usage and clear this field",
    "limitations": [],
    "diagram": null
  }
}
```

Each file needs `path` and either `serves: ["AC1"]` or a nonempty `why`.
Each test needs `path`, boolean `new`, `why_new_file` (required when new), and
`cases: [{"name": "...", "covers": ["AC1"], "seam": "..."}]`.
An explicit testing waiver is `{"ac": "AC1", "reason": "..."}` and is approved
as part of this document. Step files and test paths must appear in `files`.

Follow `.aidlc/policies/writing.md` for PR fields and audience-specific usage.
Add a diagram only when useful. Keep material limitations visible; do not put
them only in details.
