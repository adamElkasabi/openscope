# Step 14b — factor catalog frontend ownership

This independently gated milestone follows Step 14a and the confirmed CI repair.
It closes **factors only**, not classification, planning, disclosure, PCAF, suppliers,
tagging, workspace or the final Step 15 test/harness/lifecycle cleanup.

## Real owners and consumers

| Former owner | Actual owner after 14b |
|---|---|
| `core/api/api.service.ts::factors` | `features/factors/data-access/factor.api.ts::FactorsApi.factors` |
| Core `Factor` / `FactorPage` aliases | `features/factors/data-access/factor.models.ts`, directly using unchanged generated types |
| `pages/factors.ts` query/result/error orchestration | Route-scoped `features/factors/state/factors.state.ts` |
| `pages/factors.ts` table/filter/pagination markup and gas projection | `features/factors/components/factors-view.{ts,html}` |
| `/factors` lazy route and initialization | `features/factors/pages/factors.ts`, providing a separate state instance |

The old factors page file, old aggregate endpoint method and core feature-model
aliases are actually removed. There is no forwarding module, duplicate endpoint,
core-to-feature import, or renamed all-feature service. HTTP consumes the existing
shared parameter encoder and returns existing generated response values unchanged.

The classification review route now explicitly injects `FactorsApi` for its existing
`spend_only=true&limit=2000` lookup, and imports the factor model from its real owner.
Only that collaborator changes: its existing review/run/audit behavior and markup
are retained. Its still-monolithic classification presentation/state/transport is
**Step 14c work**, not called migrated because it now consumes factor transport.
`core/api/api.service.ts` still owns the remaining classification/planning/disclosure
methods until their separately gated extraction. It must not remain permanently.

## Preserved behavior, including intentional non-fixes

- Search runs once on route construction and on submit/previous/next intent, not
  every draft edit. Page size remains 50. Scope conversion, untrimmed search text,
  null/undefined/empty query omission and explicit zero/false are unchanged.
- State commits rows, count and offset together on success and clears the error
  then. A failed search retains the last successful rows/count/offset. A retry does
  not hide an existing error while pending. No new loading screen or empty-state
  precedence is introduced. The existing empty range is still `1–0`.
- Existing overlapping requests retain **completion-order semantics**, not a new
  latest-request-wins, cancellation, replay, cache or lifecycle policy. That behavior
  is explicitly tested rather than silently improved during extraction. Step 15's
  resource/lifecycle work remains visible.
- Zero aggregate factors render as aggregate zero, not per-gas fallback. Only null
  aggregate factors enumerate gases with the original `toPrecision(4)`. Source,
  GWP basis, activity unit, scope/category and illustrative warning remain intact.
- The pure view receives inputs and emits draft/search intents. It injects no HTTP,
  feature state, auth, router or runtime client. Typed native form-value extraction
  replaces template `$any` without trimming/coercing the underlying string.
- Different route instances own different draft/result/error signals. State does
  not fetch merely by construction; the thin route performs the original initial
  search. Stores have no Router or presentation dependency.

No accounting methods, source datasets, factor numbers, response schema, backend,
Python tests, security policies, locked dependency versions or browser projects
change. This is not a factor-coverage or regulatory-compliance milestone.

## Enforcement and independent acceptance

Semantic ESLint now includes factors alongside core/shared/inventories, without
new rule suppressions, type escapes or blanket ignores. Strict application/test
TypeScript and Angular templates remain global. The whole-app AST import checker
now enforces factors' data-access/state/presentation/route direction, removed owner
absence and no reverse feature dependency, with positive/negative controls covering
normal imports, re-exports and lazy imports.

Before production edits, **18 independent HTTP/DOM preservation tests** passed on
the unchanged Step 14a implementation: 12 transport contracts and 6 route contracts.
Their executable assertions and synthetic wire fixtures are retained against the
native owners; only collaborator imports/names change. Added ownership tests cover
provider-free presentation, pure draft/search output, actual per-route state isolation,
retry/error retention, and the existing classification review consumer's exact HTTP
lookup. Existing chart/auth/inventory/format/shell/browser tests are retained.

The external executable preservation audit compares original request/method bodies,
review consumer projection, template AST, retained preflight assertions, all unchanged
backend/test/example blobs, lockfile/schema bytes and unrelated frontend files.
Observed strict/style/unit/build/all-browser, full supported-Python/PostgreSQL,
factor-manifest and exact-tree patch/ZIP reconstruction results belong in the
external delivery report. Raw logs/JUnit/JSON dumps remain ignored or external,
never tracked as source. No hosted CI rerun, push, publication, Docker execution
or deployment is claimed by a local gate.
