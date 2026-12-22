# Step 14d — planning frontend ownership

Scope: `/pathways`, `/pathways/:id`, scenario/lever editing and persistence,
simulation, theme-driven trajectory/MACC rendering, and existing ESRS E1-4 target
presentation/download. Disclosure transport and the disclosure page are Step 14e,
not silently included because the target output has an ESRS name. PCAF, suppliers,
tagging and workspace remain separate 14f–14i milestones.

## Native ownership

| Previous owner | Native owner and responsibility |
|---|---|
| Planning methods in `core/api/api.service.ts` | `features/planning/data-access/planning.api.ts`: actual pathway, targets-blob and demo HTTP implementations |
| Planning aliases in `core/api/contracts.ts` | `planning.models.ts`: unchanged generated scenario/lever/pathway/targets types, native intent and explicit inventory type composition |
| Browser storage embedded in `pages/pathways.ts` | `data-access/scenario.storage.ts`: actual per-inventory key, JSON and exception effects |
| DOM download embedded in the page | `data-access/targets.download.ts`: actual object URL, filename, anchor click and deferred revocation effects |
| Page-owned HTTP/state/edit mutations | Per-route `state/planning.state.ts`; exact scenario/lever defaults in `state/scenario.defaults.ts` |
| Page-owned UI and projections | `components/pathways-view.{ts,html}`: signal inputs, typed intent outputs, native event conversion, charts and tables |
| `pages/targets-panel.ts` | Native `components/targets-panel.ts`: actual unchanged target/readiness presentation and format outputs |
| Root pathways route | `features/planning/pages/pathways.ts`: route input/effect, theme values, native view/state composition and navigation |

Both old root files are deleted, not re-exported. Aggregate planning methods and
core planning aliases are removed. The aggregate now owns disclosure only until
14e. Shared charts remain framework-free structural option builders; they do not
import planning types or feature state. No new forwarding compatibility paths.

The one transport cross-feature edge is the explicit inventory API consumed by
`PlanningState`; native models explicitly compose inventory types. This is not
permission to consume inventory state/UI, classification, or disclosure transports.
Presentation has no injected HTTP, state, theme, auth or navigation service;
RouterLink and ECharts' normal presentation providers remain appropriate. The
route passes reactive theme tokens as plain data. State has no Router, chart or
browser persistence/DOM implementation. Actual route instances own separate state.

## Preserved behavior and deliberate non-changes

- One metadata request and the existing route-input load effect remain. The original
  inventory list/selection policy is preserved: an explicit nonzero numeric ID is
  fetched even if absent from the list; zero/NaN do not select an inventory. No new
  fallback, navigation, cancellation or latest-response policy is invented.
- Loading/empty/scenario/error precedence remains unchanged. Inventory load clears
  the result and restores that inventory's draft, falling back to the same defaults
  and reporting-year/previous-calendar-year selection.
- Key prefix is still `openscope.scenario.`. JSON is parsed as before without adding
  shape/schema validation. Malformed/unavailable storage falls back; write failures
  retain in-memory changes. A missing selected inventory prevents persistence.
- Every default scenario, seed, simulation count, uncertainty, target/discount rate,
  lever field, ID generation, first-open marker, growth/lever/selector merge and
  removal behavior is retained. Existing count-based lever-ID reuse is not fixed.
- Typed native event access replaces `$any` only. Blank numeric inputs still use
  unary plus/Number (zero), not `valueAsNumber` (NaN); percentages still divide by
  100. Currency uppercases without trimming. Selector lists retain duplicates,
  positive-integer filtering and null-for-empty behavior; blank text remains null.
- Demo loads the same scenario, first-open marker and persistence, then immediately
  simulates. Simulation retains an earlier result during a new request/failure,
  with the same busy/error sequence. Other edits do not silently invalidate results.
- Result tables, scope-group thresholds/probabilities, formatted changes, warnings,
  trajectory bands and MACC filtering/order/currency remain the original projections.
  Targets retain original blocker-only readiness, labels, icons, values and formats.
- Targets download still posts the captured scenario, uses the same filename and
  asynchronously revokes the object URL after the anchor click. Download/demo do
  not gain simulation busy handling or a new error-clearing policy.

Broader uncancelled load/demo/simulation races, subscriptions, stale-result policy,
JSON-shape limitations and resource/lifecycle closure remain visible for Step 15.
No caching, schema validation, accounting change or resource redesign is hidden in
this move. No backend, Python test, financial fixture, provider dataset, dependency
version, generated contract or browser project is changed.

## Independent gates

Before production extraction, **30 independent contracts** passed on the unchanged
Step 14c source: five HTTP, 22 route/orchestration/storage/download and three targets
presentation cases. Those executable assertions are retained against the real new
owners; only native imports and the state-harness lookup change. Original 141 tests
remain untouched. Added owner tests cover real route composition/isolation, pure
view intents/formatting/charts, state without Router/auth/theme providers, exact
defaults and the native persistence boundary.

Semantic ESLint expands to planning without relaxing rules or suppressions. Global
strict TypeScript/templates and formatting remain required. The AST owner checker
adds planning to transport/state/presentation/route rules and rejects removed paths,
aggregate feedback, injected presentation services, storage feedback and unapproved
cross-feature access; executable positive/negative controls accompany the rules.

The external preservation audit verifies whole HTTP/orchestration/projection ASTs,
state initializers/defaults, route effect/navigation and explicit input/intent wiring,
complete Angular template ASTs, storage/download effects, retained baseline tests,
all unrelated frontend files and backend/test/example blobs, schemas and lockfile.
Full supported-Python/real-PostgreSQL/static/docs/frontend/build/all-browser and
source ZIP/deletion-aware patch reconstruction results live in external artifacts.
Raw logs, JUnit, verification JSON and extraction scripts are never tracked source.

**Next: Step 14e disclosure.** Steps 14f–14i and final Step 15 mixed-test/harness/
contributor/resource closure remain independently gated. No new method/coverage,
hosted milestone success, push, publication, Docker execution or deployment is claimed.
