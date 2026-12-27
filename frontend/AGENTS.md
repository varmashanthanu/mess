# Angular application

Angular 18 standalone components, TypeScript, Karma/Jasmine, and SCSS.
Use the Node version in [.nvmrc](.nvmrc) and install with `npm ci` in this directory.
Routes are in [app.routes.ts](src/app/app.routes.ts); startup providers are in
[app.config.ts](src/app/app.config.ts). Read the core/shared guides as applicable.

From this directory: `npm run test:ci` runs headless tests with LCOV;
`npm run build` builds production. Run `node node_modules/typescript/bin/tsc --noEmit
-p tsconfig.app.json` for types. Chrome must be installed. The root Prettier config
applies only to files you change; do not reformat the entire application.

Reuse service/model contracts in [core](src/app/core). Components under
[features/orders](src/app/features/orders) and [features/fleet](src/app/features/fleet)
are existing UI examples. Preserve French/English translations in [public/i18n](public/i18n).
Test visible behavior and public service seams; the initial baseline has only the
root component spec, so feature coverage must be added with each approved feature.
