# Step 14f — PCAF frontend ownership

## Scope and native owners

This gate moves only the existing `/pcaf` frontend. It introduces no accounting
method, coverage, validation rule, dependency, persistence, schema or API change.

| Responsibility | Native owner |
| --- | --- |
| Existing portfolio/result/saved/methodology wire interfaces | `web/src/app/features/pcaf/data-access/pcaf.models.ts` |
| Methodology/templates/list/calculate/save HTTP contracts | `data-access/pcaf.api.ts` in that feature |
| Initial requests, JSON editor/template state, errors/busy, saved refresh/load, submitted snapshot and download orchestration | `state/pcaf.state.ts` |
| Concrete JSON/DOM/object-URL download effects | `data-access/pcaf.download.ts` |
| Service-independent inputs/intents, complete result/methodology/editor/saved markup and formatting | `components/pcaf-view.ts` and `.html` |
| Route-local state provisioning and explicit data/intent wiring | `pages/pcaf.ts` |

The old `web/src/app/pages/pcaf.ts` is deleted, not retained as a forwarding
wrapper. Lazy routing targets the native owner. State is provided by each route
component, not globally. The native HTTP owner does not import routes or state.
Presentation injects no service and accepts only values/emits typed intents.
Semantic ESLint includes this feature; whole-tree AST boundary controls cover
removed imports, reverse dependencies, service injection and cross-feature access.

## Independent preservation reference

Before any production extraction, **26 tests in three files passed against the
original page**. The reference includes independent synthetic portfolios/results
and the original local wire shapes, not regenerated API expectations. Executable
assertions remain unchanged; the shared harness changes only imports and lookup
from page instance to its provided native state. Additional native API, state,
provider-free view, standalone browser-download effects, route isolation and unchanged-destruction-policy tests give
**eight new ownership tests**, not replacements for prior coverage.

An external source-preservation audit compares complete TypeScript method/initializer
ASTs and the complete Angular template AST, with only enumerated HTTP-owner and
input/intent rewiring. It also checks all four wire interfaces, original preflight
assertions, and unrelated source byte identity against the actual user main
`bb5ba7b56f76b6f133427b0afb9e3db672d261d1`. Raw logs, JUnit and JSON evidence remain
ignored/local or in the separate evidence download, not tracked source.

## Preserved contracts and deliberate non-fixes

- The original three startup GETs and selected default template/key ordering stay
  unchanged. A missing key remains a no-op, not automatic template selection.
- JSON is parsed without normalization; only explicit numeric `schema_version: 2`
  passes the existing local version check. Historic saved snapshots remain
  viewable, downloadable and unchanged, not silently upgraded or resaved as v2.
- Calculate posts to `/api/pcaf/calculate` without persistence. Immutable save
  posts to `/api/pcaf/portfolios` and refreshes the list only after success.
- The saved/calculated input snapshot is cloned at the same points. Download uses
  the exact submitted snapshot and displayed result, never later editor changes
  or the save response's potentially different input. JSON shape/indentation,
  MIME type, filename, anchor click and 1,000 ms URL revocation stay unchanged.
- Busy/error/old-result transitions, refresh failure retention, parallel startup,
  overlapping response order and post-destroy subscriptions are deliberately
  preserved. There is no new latest-wins, cancellation, retry, cleanup or request
  deduplication policy hidden in this ownership change.
- Complete original synthetic/methodology caveats, coverage limitations, scopes,
  separate quality, completeness/non-filing warning, issues/exclusions, traces,
  by-asset JSON, basis, saved empty state and legacy warning remain. Null versus
  zero, direct attribution, missing Scope 3, percentage/year formatting and enabled
  editor/template controls during a calculation retain their original meaning.

## Gate and remaining work

The external acceptance report records observed full frontend/backend gates,
byte-identical API regeneration, exact source identity and deletion-aware patch
reconstruction. No previous tests, browser projects or acceptance assertions are
removed. Suppliers, XBRL/tagging, workspace/account/auth and common harness/lifecycle
closure remain separate: **14g, 14h, 14i and 15 are still mandatory**. No push or
deployment is included in this local gate.
