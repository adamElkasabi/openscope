# Step 14e — disclosure frontend ownership

Scope: `/disclosure`, `/disclosure/:id`, existing ESRS E1-6/E1-5 and IFRS S2 report
inputs, comparison selection, readiness/table/basis presentation and CSV/Markdown/
JSON export links. Planning-derived E1-4 remains with planning. XBRL tagging and
workspace transport are not pulled into this move; PCAF, suppliers, tagging and
workspace remain separately gated Steps 14f–14i.

## Native owners and exhausted aggregate removal

| Previous owner | Native owner and responsibility |
|---|---|
| Last two methods in `core/api/api.service.ts` | `features/disclosure/data-access/disclosure.api.ts`: actual GET and exact export-URL/query construction |
| Disclosure output/query aliases in `core/api/contracts.ts` | `disclosure.models.ts`: unchanged generated report, complete existing nullable query interface, framework/grid/format/intent types and explicit inventory type composition |
| Page-owned report inputs/query/HTTP | Route-scoped `state/disclosure.state.ts`: actual draft signals, query projection, inventory/report loads, response/error handling, export projections and comparison-selection lock/reset state |
| `pages/disclosure.ts` presentation | Service-free `components/disclosure-view.{ts,html}`: original report/table/readiness/basis, native conversions, typed intents and supplied export URLs |
| Old root page route/effects | `features/disclosure/pages/disclosure.ts`: route input, both original effects, exact current cleanup and navigation/finally wiring |
| Remaining generic Meta/DemoOut aliases in exhausted contracts file | `core/api/runtime.models.ts`: native generated runtime types; `runtime.api.ts` changes its type import only |

The root disclosure page, exhausted aggregate API service and aggregate contracts
file are actually deleted, not retained as forwarding/re-export compatibility
paths. Runtime wire types have a real core owner rather than keeping an exhausted
feature-type collection alive. Generated network contracts remain unchanged.

Disclosure's one transport cross-feature edge is the native inventory API in its
explicit state composition point; models compose native inventory summary types.
This does not permit access to inventory state/UI or planning/classification/PCAF/
tagging transport. The view injects no HTTP, feature state, auth, runtime or Router
service. RouterLink remains normal presentation. The route binds state and intents,
not HTTP clients. Native state is constructible without Router/auth/theme/runtime
providers. Separate actual route instances own separate draft/result signals.

## Preserved behavior, not policy cleanup

- Keep the inventory list request, loaded/error ordering and exact selection rule:
  explicit strings use Number even for zero/NaN or IDs absent from the list;
  only an absent/empty ID selects the first available inventory or null.
- Keep both route effects. The report effect tracks inventory ID and the entire
  query, skips only null IDs, and unsubscribes its previous request on rerun and
  actual route destruction. Its exact latest-input policy is not replaced with a
  cache, shared replay, debounce or broader load/navigation lifecycle redesign.
- Success replaces the report and clears error; starting another request does not
  clear an earlier report/error. Failure retains the earlier report. The inventory
  list subscription keeps its existing broader lifecycle limitations for Step 15.
- Query omission/null/zero semantics stay exact: prior/base IDs remain nullable;
  ESRS-only drafts are omitted for ISSB without erasing them; zero revenue stays
  numeric but omits currency through the existing truthiness check; currency
  uppercases without trimming. ETS zero is retained. Grid is included only if
  every component is non-null, including a complete all-zero grid.
- Export links always use the current input query, not the last successful report's
  query. The native state supplies all three pure URL values to presentation using
  the original URL builder; a null inventory still gives '#'. Encoding, query
  field/order/format behavior, same-origin anchors and download attributes stay intact.
- Selecting the reporting inventory locks the existing input fieldset, resets prior
  and base IDs before raw-string navigation, and unlocks in the existing Promise
  finally callback. False/rejected navigation does not gain a new policy. Framework
  buttons remain outside that fieldset, just as before. No new validation or edit
  guard is hidden in the extraction; existing navigation rejection handling remains
  visible for final lifecycle/harness work.
- Native helpers retain blank-to-null versus Number conversion, one-decimal en-GB
  formatting, null-versus-zero cells and signed percent changes. Section labels,
  total-row emphasis, indentation, readiness's server-ready flag, blocker counting,
  unknown-level fallbacks, basis and legal/version caveat remain unchanged.
- Typed native event access replaces the single migrated `$any` currency access;
  there is no new currency, numeric, readiness or accounting interpretation.

No backend, Python test, provider dataset, financial fixture, security mode,
generated contract, dependency version or browser project changes. Existing broader
request races, resources/subscriptions, comparison-navigation/rejection and harness
limitations are not silently fixed or represented as final Step 15 closure.

## Independent gates

Before production extraction, **30 independent contracts** passed against the
unchanged Step 14d implementation: six HTTP/export, 19 route/state/cancellation/
selection and five actually rendered report/form cases. Their executable assertions
remain after native imports and explicit native state-harness lookup only. All
previous 183 frontend tests remain untouched. Nine added native-owner tests cover
service-free view inputs/intents, actual route composition/cleanup/locking, state
isolation, native state without navigation providers and current-query export values.

Semantic ESLint expands to disclosure without suppressions or relaxed rules. Global
strict TypeScript/templates and formatting remain gates. Whole-app AST checks now
reject the removed aggregate paths as well as disclosure transport/state/UI feedback,
UI injection/storage and unapproved cross-feature access; executable positive and
negative controls accompany the actual rules.

The external audit compares entire HTTP/query, state initializer/projection/method,
subscription callback, presentation conversion/formatting and Angular template ASTs;
both original route effects and cleanup; exact selection reset/navigation/finally;
explicit data/intent/export wiring; the complete query type; runtime import-only
migration; retained original tests; all unrelated frontend and backend/test/example
blobs; generated schemas and lockfile. Source ZIP and deletion-aware patch must also
reconstruct the exact tree from the user's pushed source. Observed full supported-
Python/real-PostgreSQL/static/docs/frontend/build/all-browser results are external
artifacts. Raw logs, JUnit, JSON dumps and extraction scripts are never tracked source.

**Next: Step 14f PCAF.** Suppliers, tagging and workspace (14g–14i), then final Step
15 mixed Python-test layout, E2E harness, contributor, resource and lifecycle closure
remain mandatory and independently gated. This milestone adds no accounting method
or provider coverage and claims no new hosted push, Actions rerun, Docker execution,
publication or deployment.
