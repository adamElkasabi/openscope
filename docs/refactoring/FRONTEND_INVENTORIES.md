# Step 14a — shared frontend boundaries and inventories

This bounded milestone starts Step 14; it does **not** complete Steps 14b–14i or
Step 15. The external delivery report records the observed acceptance gates and
exact commit/tree. Raw logs, migration scripts and verification JSON remain ignored
or external, not tracked source.

## Actual owners and dependency direction

- `core/api/generated/schema.d.ts`: unchanged generated OpenAPI contract bytes.
  The generator, CI comparison and Prettier exclusion move with the file. No
  handwritten type pretends that an existing arbitrary-dictionary response has
  become a precise backend DTO.
- `core/api/{contracts,params,errors,runtime.api}.ts`: existing non-inventory generated
  aliases, query omission rules, error projection and server metadata/demo transport.
  Core has no dependency on inventory or another feature.
- `core/auth/{auth.models,auth.service,workspace.guard,session.interceptor}.ts`:
  unchanged session projection, login/registration/logout behavior, route decisions
  and 401 exemptions. The existing handwritten auth response model stays explicit;
  it is not represented as a newly generated server schema. No authentication,
  cookie, secret, MFA or supplier-portal security policy changes.
- `core/theme/theme.service.ts`: the existing browser theme/storage/token adapter.
  Framework-free chart tokens now belong to `shared/charts/tokens.ts`.
- `shared/{format,charts,ui}/`: actual formatting, pure chart option builders and
  stat/notice/chart/empty-state primitives. Shared chart builders no longer import
  a theme service, directly or through an alias.
- `features/inventories/data-access/`: the real five inventory HTTP methods and
  generated inventory/line aliases, plus typed multipart form/request values.
  There is no wrapper delegating to the old aggregate client.
- `features/inventories/state/`: real per-route overview/demo and line loading state.
  Stores are provided by each route container, not globally shared inventory
  selection. State knows neither Router nor presentation components.
- `features/inventories/components/`: overview charts/tables, line filtering/audit
  expansion and the activity upload form. They receive input data/tokens/busy state
  and emit intent/request values. No HTTP client, feature store, auth service or
  Router service is injected into these components. RouterLink is presentation.
- `features/inventories/pages/`: thin lazy route containers connect route inputs,
  feature state, theme tokens and navigation. `/overview`, `/overview/:id`,
  `/overview/:id/lines` and `/upload` retain their route behavior.

Old `api/`, `charts/`, root formatting/auth/theme/UI and overview/line page entries
are removed, not retained as forwarding modules. Consumers import actual owners.
The existing Angular selectors, chart palette, labels, tables, trace rendering,
error/empty/loading precedence and generated contract interpretation are retained.
Typed native form-event helpers replace `$any` in the extracted inventory templates;
number input still uses `valueAsNumber` (including NaN), and the first-file/null
and checkbox semantics do not change. Upload year/category-3 multipart omission
rules are deliberately preserved, not silently "corrected" during extraction.

## Honest remaining intermediate boundaries

`core/api/api.service.ts` temporarily owns **only the not-yet-migrated feature HTTP
methods** (factors, classification, planning and disclosure). Inventory/runtime
methods are genuinely extracted; there is no reverse dependency or duplicate
implementation. That remaining aggregate must disappear through the corresponding
separately gated Step 14 features. Its continued existence is not final frontend
architecture acceptance.

The upload route still composes inventory and purchase-ledger forms, preserving
its existing **shared busy/error** behavior. The inventory form/transport are now
owned by inventory; purchase-ledger presentation/orchestration stays with the
existing route until classification's gate. Other feature pages change only
imports and explicit inventory/runtime transport collaborators here, not their
state/policy/transport ownership. The large planning/disclosure/PCAF/supplier/tagging/
workspace pages remain mandatory later work, not declared solved by moving files.

No request cancellation, stale-response policy, replay/cache semantics or subscription
lifetime redesign is bundled into this preservation step. Step 15's remaining
harness/framework/resource/lifecycle work remains visible. E2E folders, security
modes, browser projects, backend production code and Python tests are unchanged.

## Strict tooling as observed increments, not hidden waivers

Before production edits, a pristine-source probe passed TypeScript `--strict` and
an independent temporary Angular configuration with `strictTemplates: true`.
These are now enabled in the real shared tsconfig. `npm run typecheck` checks the
**entire app, all unit-test TypeScript and strict Angular templates**.

`npm run lint` adds real ESLint semantic checks (recommended TypeScript rules,
no explicit any, consistent type imports and zero-warning acceptance) across the
migrated **core/shared/inventory** surfaces. Unmigrated feature pages are not claimed
to have passed semantic lint; expand this explicit scope as each feature migrates.
Generated code is excluded rather than hand-edited. Existing chart assertions now
use a structural inspection type instead of an `any` test escape; their expected
values and assertions are retained. No rule-disable comments or blanket type ignores
are introduced to obtain green checks.

A TypeScript-AST boundary checker scans the **complete application tree**, including
lazy imports and re-exports, with positive/negative controls. It rejects removed
owners, core/shared reverse dependencies, HTTP in inventory presentation/state/routes,
state-to-UI, route-to-transport and presentation-to-store/transport/core coupling.
These checks, semantic lint, strict types/templates and deterministic generated-type
sync run in CI alongside all previous frontend/browser/backend gates. Broadening
Prettier to templates also formats the existing `src/index.html`; no markup
semantics or UI design is changed.

New tooling is pinned in the lockfile. All pre-existing locked dependency versions
are preserved. Existing dependency-audit findings are not silently upgraded or
called fixed by a feature refactor; the external report records the observed audit.

## Independent preservation and tests

The accepted Step 13 archive is the independent baseline. **32 new preflight tests**
(20 inventory HTTP, 12 auth/session) pass against the original production source
before extraction, then retain their assertions against the native owners. They
freeze inventory URLs/verbs, query and multipart omissions, error identity, full
session projection, registration/login/logout, MFA route decisions and 401 exemptions.
No numerical/backend/wire fixture is regenerated from moved code.

Additional state/presentation/route tests cover default/explicit/empty inventory
selection, failure projection, demo busy/navigation intent, route-state isolation,
null data quality versus zero and separate location/market totals, HTTP-free upload
presentation and actual route multipart/busy/failure/navigation integration.
Existing line search/audit accessibility and chart/format/shell assertions remain.
Browser checks continue to exercise actual charts, light/dark accessibility, phone
layout, upload flows, authenticated workspaces, supplier quarantine/reversal,
versioned PCAF and XBRL stale/export security boundaries.

The external executable audit compares complete method/projection ASTs and templates,
not just moved filenames. Backend/test/example files, OpenAPI, generated TypeScript,
all existing locked dependency versions and pristine preflight expectations remain
independently checked. No new accounting method, dataset coverage, rounding, FX,
reporting period interpretation or persistence/schema migration is authorized.
