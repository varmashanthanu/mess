# Shared UI

Reusable standalone UI lives in [components](components). Examples are
[sidebar](components/sidebar/sidebar.component.ts),
[topbar](components/topbar/topbar.component.ts), and
[workspace switcher](components/workspace-switcher/workspace-switcher.component.ts).

Preserve accessible controls, translated visible text, role-dependent navigation,
and workspace switching behavior. Reuse core services rather than adding parallel
state. Extend nearby specs or justify new ones in the plan. From `frontend`, run
`npm run test:ci`; assert user-visible outcomes, not private component internals.
