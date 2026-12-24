# OpenScope web dashboard

Angular 22 standalone components, signals and zoneless change detection, with
Tailwind CSS and Apache ECharts. Use Node 22 on `PATH`, including worker processes.
Install the backend from the repository root with `pip install -e '.[dev]'`.

## Development

From `web/`:

```sh
npm ci
npm start                 # localhost:4200; /api proxies to localhost:8000
npm run lint              # all core/shared/features plus whole-app boundaries
npm run typecheck         # strict app/test/browser types and Angular templates
npx ng test --watch=false  # Vitest units
npm run build             # dist/web/browser
npm run gen:api            # backend OpenAPI and generated TypeScript
```

Start the API separately using the [project instructions](../README.md). Private
mode requires [identity provisioning](../docs/IDENTITY_DEPLOYMENT.md); public-demo
mode is only for shared samples, never confidential data. API generation requires
the backend dependencies and must not change contracts during a polishing pass.

## Ownership

- `core/api/`: generated contracts and shared HTTP transport.
- `core/auth/`: session, guards and interceptor; `core/theme/`: browser theme adapter.
- `shared/ui/`, `shared/format/`, `shared/charts/`: presentation and pure formatting.
- `features/{inventories,factors,classification,planning,disclosure,pcaf,suppliers,tagging,workspace}/`:
  native feature pages/components, state and data access, as appropriate.
- `pages/`: reserved by the boundary checker; retired aggregate pages do not belong here.

Semantic ESLint covers core, shared and every feature. Generated API types are
excluded from hand-written-source lint, but remain checked through TypeScript and
contract generation. `scripts/check-boundaries.mjs` and its regression suite enforce
import ownership; do not bypass them with cross-feature implementation imports.

## Browser verification

```sh
npx playwright install chromium
npm run build
E2E_MODE=public npm run e2e
E2E_MODE=workspace npm run e2e
```

`playwright.config.ts` is the only configuration; `E2E_MODE=all` is the default.
Public desktop/mobile and authenticated workspace projects use distinct databases,
servers and security policies. Sequential modes reduce peak memory without merging
those policies. `e2e-support/` owns setup, teardown, runtime/CSP and accessibility
helpers. Expected negative HTTP responses must be exact endpoint/status exceptions,
not general console-error suppression.

See [CONTRIBUTING.md](../CONTRIBUTING.md) for the full formatting/API/static/browser
gates, test-resource ownership and evidence policy. Local results do not imply a
hosted CI success, production assurance or deployment.
