# openscope web dashboard

Angular 22 (standalone components, signals, zoneless) + Tailwind CSS + Apache ECharts.

```bash
npm ci
npm start                  # http://localhost:4200, proxies /api to http://localhost:8000
npm run lint              # migrated semantic lint + whole-app import boundaries
npm run typecheck         # strict app/test types and Angular templates
npx ng test --watch=false  # unit tests (Vitest)
npx ng build               # production build → dist/web/browser
npm run gen:api            # regenerate src/app/core/api/generated/schema.d.ts from the FastAPI spec
```

Structure: `core/api/` generated contracts and remaining feature transport;
`core/auth/` session/guard/interceptor; `core/theme/` browser theme adapter;
`shared/{ui,format,charts}/` presentation and pure formatting/options;
`features/inventories/{pages,components,data-access,state}/` inventory ownership.
Other `pages/` remain separately gated Step 14 work. The remaining aggregate client
is transitional, not a completed feature migration. See
[the Step 14a migration ledger](../docs/refactoring/FRONTEND_INVENTORIES.md).

The OpenAPI/generated types remain byte-identical after their physical move.
Semantic ESLint currently covers core/shared/inventory; strict TypeScript/templates
and import-owner checks cover the entire app. Keep public-demo desktop/mobile and
authenticated-workspace browser modes distinct; Step 15 owns harness consolidation.
