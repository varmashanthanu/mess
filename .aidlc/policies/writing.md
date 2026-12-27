# Writing and pull requests

Apply this policy to generated intent, plans, PRs, context guides, handoffs, and
other documentation. Preserve verbatim user requirements, code, quoted evidence,
and exact UI labels. Do not rewrite existing documentation outside the task scope.

## Writing style

Follow [Google Technical Writing One](https://developers.google.com/tech-writing/one)
and the [Google developer style guide](https://developers.google.com/style/highlights).
Lead with the reader's goal or the concrete problem and outcome. Use active voice,
plain words, consistent terminology, and one topic per paragraph. Explain unfamiliar
terms on first use. Prefer short sentences and sentence-case headings.
Address instructions to “you.” Put prerequisites and conditions before actions.
Use numbered steps for procedures, bold for exact UI labels, and code formatting
for commands and identifiers. Use descriptive links. Avoid unexplained acronyms,
filler, vague claims, and implementation details that do not help the audience.

## PR content

Store publication fields in the plan's `pr` object before plan approval. Keep them
accurate as implementation evolves; changes require plan reapproval and fresh evidence.
Old plans without `pr` must be amended and reapproved; never invent migration approvals.

- `title`: a specific outcome, one line, at most 72 characters. This is a repository
  convention, not a Google limit. Do not prefix the feature ID or truncate prose.
- Purpose: use the approved intent's Problem section; identify the audience and need.
- `changes`: describe the final solution, not the chronology of implementation.
- `usage`: a list of audience-specific procedures. Each entry has `audience`
  (end user, administrator, developer, or operator), `prerequisites` (list), `steps`
  (nonempty list), and `expected_result`. Optional `example` has `language` and `code`.
  Supported languages: text, bash, json, http, python, typescript.
- For frontend changes, use actual screen names and UI labels. For Django admin,
  state the required permission, admin page, action, and result. For APIs, show a
  representative request and response when useful. Never invent routes or permissions.
- If usage is irrelevant, use an empty list and explain `usage_omission_reason`.
  Do not add filler procedures for internal refactoring. Otherwise leave that reason empty.
- `limitations`: list material restrictions, migration/rollout requirements, or risks;
  use an empty list only when none are known. Keep these and open findings visible.
- `diagram`: null unless a small diagram explains a flow or interaction more clearly.
  Otherwise supply `mermaid` (flowchart or sequenceDiagram, at most 25 lines, no fences
  or directives) and `explanation` as a readable text equivalent. Avoid decoration.

The generator emits Purpose, Changes, optional How to use, and Validation. It keeps
feature identity in the body and preserves detailed AC mappings, command records,
review history, approvals, and source documents in collapsible sections. It reports
verification from recorded evidence, never from prose claims or planned test names.

## Review

Check audience fit, factual accuracy, concise titles, usable steps, expected results,
and whether a diagram helps. Inspect any diagram for valid syntax and clear labels.
The deterministic validator checks fields and limits, not English quality or full
Mermaid grammar. Treat misleading instructions as substantive findings; keep purely
stylistic preferences within the existing nit budget. Do not invent a style score.
