# Step 14c — classification review and ledger upload frontend ownership

This independently gated milestone follows the exact Step 14b tree pushed to
`df12464f4fded24c2a22be3570206a59af065ba9`. Its public Actions run
`51087030346` completed successfully before accepting this milestone's work.
The external evidence records that run, exact source comparison and new local gates.
This closes **classification frontend ownership only**, not 14d–14i or Step 15.

## Actual owners and dependency direction

| Former owner | Real owner after 14c |
|---|---|
| Seven classification methods on `core/api/api.service.ts` | `features/classification/data-access/classification.api.ts` — actual HTTP bodies |
| Core Run/RunLine/ReviewIn/Audit/ExportOut aliases | `features/classification/data-access/classification.models.ts` — unchanged generated wire types |
| Reviewer's `localStorage` key/read/write/exception handling in the page | `features/classification/data-access/reviewer.storage.ts` — actual browser effects |
| Review HTTP orchestration, result/status/edit/reviewer signals and actions | Route-provided `features/classification/state/review.state.ts` |
| Review display projections, formerly shared classification status labels, table/audit/override markup and UI intent | `features/classification/components/review-view.{ts,html}` |
| Review route inputs, both existing effects, line-request cleanup and navigation | Thin `features/classification/pages/review.ts` |
| Ledger form values, native file/number/checkbox handling and submission | `features/classification/components/ledger-upload-form.{ts,html}` |
| The existing mixed upload route's common metadata/busy/error orchestration | Route-provided `features/classification/state/upload.state.ts` |
| Mixed upload route layout and navigation | Thin `features/classification/pages/upload.{ts,html}` |

The old root review/upload page files, seven aggregate methods and core
classification aliases are **deleted**, not forwarded or dynamically registered.
The remaining aggregate has planning/disclosure methods only, until 14d–14e.
No shared feature hub, duplicate endpoint, core-to-feature feedback or renamed
all-feature service is introduced.

Review state uses the real factor API for the existing spend-factor lookup.
The mixed upload coordinator intentionally composes the existing inventory API
and native classification API: **one shared busy/error pair** still controls both
forms. The inventory form and transport remain inventory-owned. This coordinator
is route composition, not classification policy taking over inventory semantics.
The boundary checker allows only these specific native cross-feature edges in
these specific composition files, not a general exception for classification.

The classification model boundary uses existing generated response types and
explicit type-only aliases to native factor/inventory values needed by those
existing consumers. It does not relabel arbitrary dictionaries as new precise
backend DTOs or reinterpret a factor/inventory model.

## Preserved policies and intentionally unchanged limitations

- Run list selection still uses an explicit matching string ID or the first run.
  Metadata and spend factors are requested once per review state instance. The
  review route retains both original effects. Its current line subscription is
  unsubscribed on status/run changes and route destruction exactly as before.
  No new cancellation, cache, replay or latest-request policy is added elsewhere.
- Action bodies retain once-encoded line IDs, the existing accept/override/exclude
  values, reviewer trimming at send time, default empty note and untrimmed notes.
  Override factor IDs are trimmed, category strings are converted with the same
  `Number`, and factor options retain their original category-first ordering.
- An empty reviewer rejects actions locally with the original message and no HTTP
  write. Reviewer drafts and the existing browser key remain untrimmed; unavailable
  browser storage still falls back/ignores writes without becoming an auth policy.
  Reviewer display storage is not an authenticated identity or audit trust upgrade.
- A successful review clears editing and refreshes run/audit; the existing route
  effect refreshes lines. Failure retains the editor/drafts and original error.
  Export/demo route IDs retain their original numeric/string distinctions. Busy
  reset precedes navigation; export does not silently clear an earlier error.
- Loading/loaded-empty/error precedence, zero-spend denominator fallback, unknown
  confidence, failed-batch warning, source/category/factor labels, all audit text
  and per-action availability are retained by the presentation component.
- Ledger defaults remain name `Purchase ledger`, threshold 0.85 and LLM false.
  Native number inputs still allow NaN, first-file/null semantics are retained,
  currency still uppercases without trimming, and empty currency is omitted.
  API multipart false/zero/NaN serialization is unchanged. No new client validation
  or LLM capability/security policy is hidden in this move.
- Inventory and ledger uploads still share failure text and disable both submit
  buttons while either request is busy. Form drafts survive a failed upload.
  The existing inventory multipart omission rules and destination routes stay intact.

Presentation injects no HTTP, feature store, auth, runtime or navigation service;
`RouterLink` remains presentation. The ledger form works without any such provider.
Typed shared native-event helpers replace the migrated template `$any` expressions.
State performs no Router navigation or browser persistence directly. Routes bind
state and navigation, not HTTP. Separate route instances own separate state signals.

No backend, Python test, schema, expected financial output, provider dataset,
security mode, factor asset, locked dependency version or browser project changes.
Existing run-list/loading error precedence and broader request/resource lifecycle
limitations remain visible for Step 15; they are not silently fixed or suppressed.

## Independent gates and bounded remaining work

Before production extraction, **31 independent contracts** passed against the
unchanged Step 14b implementation: 16 HTTP, 12 review route and 3 ledger upload
route tests. Their executable assertions and synthetic wire values are retained
against native owners. All previously existing frontend assertions remain; the
factor-review and inventory-upload integration tests change their route imports only.
Additional storage/state/presentation/form tests exercise the actual new boundaries,
shared upload behavior, browser storage failures, route isolation and typed intents.

Semantic ESLint expands to classification without suppressions or relaxed rules;
strict app/test TypeScript and Angular templates remain global. Whole-app AST
checks now reject old owner paths, classification HTTP/UI/state/reviewer-storage
feedback and unapproved cross-feature coupling. Positive and negative controls
cover imports, aliases, re-exports, lazy imports and browser-storage access.

The external audit compares original HTTP/orchestration/display/storage bodies,
field initializers, both route effects and their cleanup, complete Angular template
ASTs (only explicit input/output/helper rewiring and edge formatting whitespace
normalized), route destinations, retained preflight and previous assertions, unchanged
backend/test/example blobs, schemas, lockfile and unrelated frontend files.
Full strict/static/docs/frontend/build/all-browser/supported-Python/real-PostgreSQL,
factor-manifest and exact user-base patch/ZIP reconstruction results are external
artifacts. Raw logs, JUnit, verification JSON and extraction scripts are never tracked.

**Next: Step 14d planning.** Disclosure, PCAF, suppliers, tagging and workspace
(14e–14i), plus final Step 15 mixed-test/harness/resource/lifecycle closure remain
mandatory and separately gated. No new accounting method, coverage, hosted push,
new milestone Actions success, publication, Docker execution or deployment is claimed.
