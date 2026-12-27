# Angular core

[services/api.service.ts](services/api.service.ts) owns API calls;
[services/auth.service.ts](services/auth.service.ts) owns authentication behavior.
[services/workspace.service.ts](services/workspace.service.ts) handles workspace
state; [guards/auth.guard.ts](guards/auth.guard.ts) checks route access. Interfaces
live in [models](models), and JWT attachment in [interceptors](interceptors).

Keep API models aligned with Django serializers. Preserve route access and workspace
state when changing login flows. Never treat a browser guard as backend authorization.
Use HttpClient testing for service contracts and public route outcomes for guards.
From `frontend`, run `npm run test:ci`; put new specs beside the code they exercise.
