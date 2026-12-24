# ADR-001 — Domain packages, inward dependencies and staged migration

**Status: ACCEPTED by the user. Baseline/lifecycle prerequisites, shared-kernel leaves 1a–1d, domain-model ownership (2), factor separation (3), accounting leaves 4a–4d and classification 5a–5d plus planning 6a–6b and PCAF schemas/dispatch 7a are complete and independently gated. See [SHARED_KERNEL.md](../refactoring/SHARED_KERNEL.md), [MODELS.md](../refactoring/MODELS.md), [FACTORS.md](../refactoring/FACTORS.md), [QUALITY.md](../refactoring/QUALITY.md), [CALCULATOR.md](../refactoring/CALCULATOR.md), [INVENTORY.md](../refactoring/INVENTORY.md), [ENERGY.md](../refactoring/ENERGY.md) and [CLASSIFICATION.md](../refactoring/CLASSIFICATION.md) and [REVIEW.md](../refactoring/REVIEW.md) and [PIPELINE.md](../refactoring/PIPELINE.md) and [ADAPTERS.md](../refactoring/ADAPTERS.md). See also [PLANNING_PATHWAYS.md](../refactoring/PLANNING_PATHWAYS.md) and [PLANNING_TARGETS.md](../refactoring/PLANNING_TARGETS.md). See [PCAF_SCHEMAS.md](../refactoring/PCAF_SCHEMAS.md) for the bounded 7a move. Other target packages remain staged work.**

Audited worktree: `/home/user/openscope-docs-fix`, commit
`dcf495a2c398fce1baee8c47f56e0158560db216`. The original read-only audit evidence lives in
`/home/user/openscope-refactoring-audit/`; this is the accepted decision record.
The live demo is left running.

## 1. Findings grounded in the current code

- **51 Python modules; 19 root-level Python files.** The main coupling hubs are
  `models.py` (22 importing modules in the conservative AST graph), `api/service.py`
  (643 lines), `api/auth.py` (597), `api/supplier_engagement.py` (637), and the
  `cli.py` command multiplexer (543). Size is a triage signal, not proof of bad design.
- `FactorRegistry` combines in-memory lookup/edition selection with CSV/resource I/O.
  `Calculator` depends on that concrete registry. `money.py` mixes conversion/index
  arithmetic and file loading. `pcaf_v2.py` combines validation, methodology,
  calculation, coverage and filesystem-loaded templates in 1,159 lines.
- Classification has a provider-client Protocol already, but it lives in the Claude
  adapter and returns `Any`; the pipeline imports the concrete `LLMClassifier`.
  Rules, supplier memory and review modules also mix pure policies with file I/O.
- Supplier incorporation policies import FastAPI `HTTPException` and SQLAlchemy
  `Session`. Authentication and supplier routes perform state transitions, timestamps,
  queries and commits. Calling a class `Service` has not produced an independent
  application boundary: it imports ORM objects, HTTP schemas and runtime settings.
- `disclosure.py` combines report models, metric construction, readiness policies and
  renderers (827 lines). `xbrl.py` combines mapping use, serialization, preflight,
  XML checks and bundle generation. These are separable, not duplicate engines.
- There is **one conservative static import SCC**: package facade `openscope`,
  `openscope.engine`, `openscope.inventory`. Root re-exports and `from openscope import
  quality, units` create facade feedback. This is **not an observed failing runtime
  circular import**: fresh baseline test processes import successfully. The graph
  includes deferred/conditional imports and package namespace edges; do not equate
  its SCC count with a proven runtime deadlock. Lightweight package initializers and
  explicit internal imports should remove the feedback.
- Root `errors.py` has three domain subclasses, but missing-resource and spend errors
  live elsewhere. AST counts find 129 `raise ValueError(...)` sites across all layers.
  Some are legitimate Pydantic field validators; do not mechanically rewrite those
  or leak infrastructure failures as business errors.
- AST inspection finds 268 of 320 public-named functions/methods lack docstrings
  (includes route closures and validator methods). This is a style-debt inventory,
  not a declaration that all 320 symbols are intended public API.
- Tests mix core math, files, HTTP and DB checks. Six test modules directly import
  helpers from other test modules; additional function-local imports also exist.
  Strict production typing passes, but **`mypy src tests` has 421 errors in 17 test
  files**: 158 untyped definitions, 243 untyped calls, and 20 other typing errors.
- Angular already uses standalone components/signals and generated types in places.
  However, PCAF, tagging and supplier pages inject `HttpClient` directly and maintain
  handwritten response interfaces. `pathways.ts` is 707 lines, `suppliers.ts` 585.
  Signals alone do not separate transport, workflow state and presentation.
- CI already checks generated API types, Python lint/format/production typing,
  Angular unit/build, both browser suites, PostgreSQL isolation and independent XBRL
  validation. Gaps: tests are not type-checked; no import-boundary gate; no ESLint
  configuration/script; TypeScript `strict` and Angular `strictTemplates` are not
  enabled. Do not describe those as existing passing lint/strict-template gates.

See `dependencies.json`, `dependencies.txt`, `repository-tree.txt`, `typing-debt.json`
and `BASELINE.md` in the original audit directory for the detailed inventory and fresh results.

## 2. Decision: cohesive domains with explicit application and adapter layers

```text
src/openscope/
  __init__.py                    # Small documented library facade, explicit __all__
  _version.py
  shared/                        # Small pure kernel, not a miscellaneous utility dump
    errors.py                    # Structured error codes + domain/application hierarchy
    reporting.py                 # Scope/method/category identifiers shared by domains
    validation.py                # Typed issue/severity values, no HTTP semantics
    units.py
    money.py                     # Pure rates/index arithmetic; no CSV loaders
    gwp.py
  factors/
    domain/{models,registry,edition}.py
    # No speculative provider-owned port; consumers own demonstrated contracts.
  accounting/
    domain/{models,calculator,inventory,energy,quality,ports}.py
    application/{calculate_inventory,ports}.py
  classify/
    domain/{models,rules,memory,review,evaluation}.py
    application/{classify_ledger,ports}.py
  planning/
    domain/{models,pathways,targets}.py
    application/{simulate,ports}.py
  pcaf/
    domain/{models,valuation,attribution,estimation,quality,coverage}.py
    domain/methods/               # Cohesive class-specific policies, not one huge module
    application/{calculate_portfolio,save_snapshot,ports}.py
    schemas/{v1,v2}.py           # Explicit historical input contracts, not duplicate APIs
    legacy/v1.py                 # Isolated legacy policy if results cannot be losslessly unified
  disclosure/
    domain/{models,metrics,readiness,coverage,targets}.py
    domain/xbrl/{profiles,mappings,validation}.py
    application/{build_disclosure,export_xbrl,ports}.py
  identity/
    domain/{models,policies}.py
    application/{sessions,enrollment,recovery,provisioning,ports}.py
  suppliers/
    domain/{models,review,allocation,evidence_policy}.py
    application/{requests,submissions,incorporation,evidence,ports}.py
  infrastructure/
    persistence/sqlalchemy/      # ORM models, repositories, UoW, RLS, lock/reservation logic
    datasets/                   # Bundled loaders, versioned assets and template readers
    files/                      # CSV/JSON/Excel import/export adapters, review/audit file I/O
    ai/anthropic.py
    validation/arelle.py         # Optional independent validator, never imported by domain
    serialization/              # Report renderers, XML instances, ZIP evidence bundles
    security/                   # Crypto, password hashing, TOTP and capability adapters
    mail/smtp.py
    scanning/clamav.py
    system/                     # Clock and ID implementations, environment configuration
  interfaces/
    api/{app,dependencies,error_mapping}.py
    api/routes/                 # One thin router per feature; no SQL/commits/policies
    api/schemas/                # Transport DTOs, explicit domain conversion
    cli/{main,commands}.py       # Commands call application use cases
    workers/{mail,evidence}.py
  bootstrap.py                  # Composition root: settings -> adapters -> use cases
```

Each package gets a documented `__init__.py` and intentionally small `__all__` where it
has public exports. Brace groups above denote individual modules, not literal filenames.
Do not create empty layers: direct pure-function calls remain appropriate when there
is no external dependency or orchestration to abstract.

### Dependency direction

```text
interfaces -> application use cases -> pure domain -> shared
bootstrap  -> interfaces + application + infrastructure (wiring only)
infrastructure -> application/domain ports (implements them)
```

- Domain cannot import FastAPI, SQLAlchemy, Anthropic, Arelle, OpenPyXL, filesystem
  loaders, CLI, infrastructure or application services. Loading and serialization I/O
  happen outside domain; pure in-memory transformations may remain pure functions.
- Cross-domain calls use published models/contracts, not another domain's private
  modules. `shared` never imports a feature. Accounting can consume factor models and
  a factor-reader Protocol; factors never import the accounting calculator.
- Planning target math must not import disclosure presentation checks. A report builder
  consumes planning outputs; shared typed issues avoid a planning/disclosure cycle.
- Protocols are owned by the consuming application/domain boundary: typed repositories,
  transaction/UoW, classifier, validator, factor loader, clock and ID generator. No
  `Session`, `Request`, `Path`, provider SDK clients or unstructured `Any` in those ports.
- Repositories alone are insufficient: tenant scoping, atomic frozen valuations,
  concurrent supplier incorporation, history immutability and outbox claims remain
  transaction-scoped application requirements enforced by adapters and integration tests.
- Immutable value objects use frozen dataclasses/Pydantic models with immutable nested
  collections or defensive copies. `frozen=True` alone does not freeze nested dictionaries.
  Mutable workflow/ORM state is not mislabeled as an immutable value object.
- Central errors distinguish validation, missing resource, unsupported methodology,
  coverage/precondition, authorization and conflict failures. HTTP/CLI mappings happen
  at the edge; provider/database errors are translated without leaking secrets.

### Abstraction admission rules (clarified during step 3)

The migration stages are **verification checkpoints, not mandatory runtime layers**.
Do not create every directory/type in the sketch unless the current behavior needs
it. Direct calls to simple calculations, lookup methods and local loader functions
are preferred to one-method wrappers, repositories and use-case classes.

- A port needs a named current consumer and a real boundary with demonstrated
  interchangeable behavior, lifecycle needs or a test double. Define only the
  operations consumed; do not expose a registry/database interface wholesale.
- Reuse by two modules alone is not admission to `shared`. A shared item must be a
  small, stable, framework/I/O-independent cross-domain concept without a natural
  feature owner. Factor edition/lookup policies belong to factors, not shared.
- Do not introduce generic Repository/Service/UseCase wrappers, empty port modules,
  or duplicated transport/domain DTOs to satisfy the diagram. Use a concrete
  function or immutable value directly when no external dependency is involved.
- Step 3 therefore adds only the accounting-owned three-operation `FactorReader`.
  Dataset and CSV loaders remain direct adapter functions; the suggested unused
  `FactorLoader`/provider-owned port module is intentionally not created.

### Tests

```text
tests/
  unit/
    shared/  factors/  accounting/  classify/  planning/  pcaf/  disclosure/
    identity/  suppliers/         # Mirrors domain and application paths within each
  integration/
    infrastructure/{files,datasets,persistence,validation,security,mail,scanning}/
    interfaces/{api,cli,workers}/
  reference/
    accounting/carbon_cases.json
    pcaf/pcaf_v2_cases.json
    disclosure/                  # Versioned XBRL/coverage/correctness fixtures
  support/{builders,fakes,contracts}/
  conftest.py                    # Small, typed fixture composition, no sibling-test imports
```

Split mixed test files by dependency, not by filename alone. Preserve test IDs/counts
where possible; record intentional splits with an assertion manifest. Core unit tests
use in-memory factors, typed repository fakes, deterministic clocks/IDs and fixed random
seeds: no DB, network, HTTP client, filesystem or provider imports. Reference tests read
fixtures at their harness boundary, then exercise pure functions. Use contract tests
for fakes and SQL adapters; retain real PostgreSQL/RLS/concurrency and Arelle gates.

### Frontend

```text
web/src/app/
  core/{auth,theme,config,api/generated}/
  shared/{ui,format,charts}/
  features/
    inventories/  classification/  factors/  planning/  disclosure/
    pcaf/  suppliers/  tagging/  workspace/
      pages/                     # Route containers: bind state, handle navigation
      components/                # Presentational inputs/outputs, no HTTP
      data-access/               # Typed feature API services, generated API contracts
      state/                     # Feature-scoped signal state when justified
  app.{ts,config.ts,routes.ts}
web/e2e/
  public-demo/  workspace/  support/
web/playwright.config.ts         # Separate projects/web servers/DBs/auth policies
```

Unify Playwright configuration and common helpers, **not test security modes**. Keep
public-demo desktop/mobile and authenticated-workspace projects separate; retain
accessibility, CSP, stale-export and negative-access assertions. Move generated types
only with matching deterministic generator/CI updates. Where OpenAPI currently exposes
`dict[str, Any]`, generated types cannot invent a typed contract: introducing precise
response DTOs is a separately reviewed API-contract step, with schema-diff tests.

## 3. Migration order — one bounded, verified step at a time

**Prerequisite requiring explicit approval:** the requested after-every-step gate
`mypy src tests` is already red. Angular unit execution also failed twice while
starting its Vitest worker (zero assertions executed), despite successful build and
browser suites. First diagnose/repair that runner baseline and establish green strict
test typing with non-moving baseline-repair increments. Do not add ignores/relax strict mode or call
an existing failure a pass. This touches multiple tests but changes no accounting
policies. If that increment is too broad, agree a prerequisite test-typing workstream
before beginning Phase 2; no migration starts against a silently waived gate.

| Order | Current modules/assets | Destination and bounded extraction |
|---|---|---|
| 0a–0b | Angular unit runner baseline; test helpers/annotations and `tests/conftest.py` | Diagnose the repeated Vitest worker-start timeout without bypassing assertions; then resolve all 421 typing errors without relaxing strict mode; establish every required gate green before moves |
| 1a–1d | `errors.py`; `units.py`; `gwp.py`; `money.py` | One leaf at a time into `shared`; move money CSV readers to file adapters; preserve numerical/rounding behavior |
| 2 | `models.py` | Split shared reporting enums, factor value types and accounting records; no arithmetic changes; immutable values deliberately scoped |
| 3 | `factors/registry.py`, `factors/__init__.py`, `factors/data/*` | Separate in-memory registry/edition policy from bundled/CSV adapters; calculator-owned FactorReader only; no unused loader Protocol; verify packaged asset hashes |
| 4a–4d | `quality.py`; `engine.py`; `inventory.py`; `energy.py` | One accounting module at a time, calculator consumes factor-reader port; preserve Category 3 and energy regressions |
| 5a–5d | `classify/models.py`, `rules.py`, `memory.py`, `pipeline.py`, `llm.py`, `ledger.py`, `review.py`, `evaluate.py`, facade/data | First models/pure rules; then memory/review; then pipeline+ports; then AI/file adapters. No live-model call required |
| 6a–6b | `pathway.py`; `targets.py` | Planning models/math first, then target policy and report composition; remove planning -> disclosure model coupling |
| 7a–7d | `pcaf.py`, `pcaf_v2.py`, `pcaf_templates.json` | Explicit v1/v2 schemas/dispatcher; valuation; class-specific attribution/estimation; snapshot use cases+template adapter, each independently gated |
| 8a–8d | `disclosure.py`, `xbrl_catalog.py`, `xbrl.py` | Report models/metrics; readiness; profile/mapping catalog; export/validation/bundle use cases and adapters |
| 9a–9c | `api/identity_security.py`, `api/auth.py`, `api/manage.py` | Domain policies+clock/crypto/mail ports, then application use cases, then concrete security/mail adapters; handlers remain temporarily wired |
| 10a–10c | `api/supplier_inventory.py`, `supplier_engagement.py`, `supplier_evidence.py` | Allocation policy; submission/review use cases; evidence/outbox/scanner adapters with transaction contracts |
| 11a–11c | `api/db.py`, `rls.py`, `service.py` | ORM/repositories+UoW; RLS/transaction binding; replace monolithic service orchestration. Preserve DB identifiers and policies; no schema migration hidden in moves |
| 12a–12c | `api/schemas.py`, `settings.py`, `protection.py`, `extensions.py`, `app.py`, `api/__init__.py` | Transport DTOs; configuration/middleware; thin feature routers and composition root. These are the last backend transports rewired |
| 13 | `cli.py`, package facade, console/ASGI/worker entry points | Thin CLI commands; update scripts/Docker/docs/demo launcher/import consumers; remove temporary old-module re-exports only after callers migrate |
| 14a–14i | `web/src/app/pages/*`, `api/*`, `charts/*`, `core/*`, `shared/*` | Shared API/auth/format/chart boundaries, then inventory -> factors -> classification -> planning -> disclosure -> PCAF -> suppliers -> tagging -> workspace, one feature per gate |
| 15 | Both E2E folders/configs, generator scripts, CI, docs | Consolidate harness without dropping projects; finalize boundary/style/typing/contract gates and contributor guide |

A row with substeps is **not** permission to batch several domains into one unchecked
commit. Each substep gets its own tests and acceptance record. Existing package
`__init__.py` modules migrate with their owned feature. Test moves follow each feature
only after common fixture dependencies are extracted.

Unify PCAF behind one version-dispatching public facade, but **do not silently reinterpret
legacy snapshots** as v2. Keep the smallest explicit legacy strategy needed to reproduce
historical calculations; remove duplicate top-level modules, not audit history. Similarly,
unify XBRL catalog/export behind `disclosure` without merging taxonomy edition, mapping
version and legal applicability into one inferred reporting-year flag.

## 4. Gates and preservation rules

After every approved migration substep, before starting the next:

1. `ruff check .`; `ruff format --check .`; **`mypy src tests`**; all `pytest` cases.
2. Import-boundary tests and unit-test isolation checks; no forbidden domain imports.
3. For API/web changes: byte/semantic OpenAPI comparison, deterministic TypeScript
   regeneration, TypeScript/Angular checks, build, unit tests and all Playwright projects.
4. PostgreSQL cases must run with a real restricted role; no skipped isolation gates.
   Re-run independent pinned-DTS/UTR positive and negative validation for XBRL changes.
5. Preserve numbers, null-vs-zero semantics, all reporting periods, currencies/scales,
   evidence hashes, source provenance and explicit unsupported states. Preserve RLS,
   secret redaction, quarantine, immutable snapshots and concurrent-use controls.
6. Keep baseline reference fixtures untouched during behavior-preserving moves. Any
   necessary accounting fix or changed schema needs a separate rationale and regression.
7. Update a migration ledger with old/new paths, check results, public compatibility
   impact and a bounded commit/revert point. Never progress on a red gate.

Local memory-limited backend runs currently use the existing runner, invoking pytest
per file; CI should additionally retain its normal full pytest invocation. They do not
have identical session-sharing semantics. Audit results must name which mode ran.

Introduce Ruff Google-docstring (`D`, Google convention), annotation (`ANN`) and complexity
rules deliberately: enforce them on migrated/new public surfaces, then expand to the
whole target tree before completion. Do not flip hundreds of existing violations into
hidden ignores. Validators, Protocol methods and private helpers need intentional style
policy. Add ESLint as a real frontend gate; Prettier is formatting, not semantic lint.
Enable TS strict/template checks in separately verified increments, not as an untested
side effect of moving components.

Final cleanup removes old-module compatibility shims/dead paths; the intentional small
root library facade remains a public API, not an accidental shim. Document any planned
import-path break/version change. Publish `docs/architecture.md`, a dependency diagram,
package APIs, port ownership and a concise feature checklist. Add CI gates for test typing,
import contracts, public docs/style, generated API sync, frontend lint/types/build/tests,
all browser modes, PostgreSQL and independent XBRL validation. Verify wheel resource
packaging after asset moves; no hidden schema/data migration is permitted.

## 5. Accounting coverage: separate workstream, not a refactoring claim

This architecture work does **not** turn 35 application mappings / 20 numeric concepts
into full ESRS coverage, enable formula completeness, or change `filing_compliant=false`.
Nor does it implement the missing PCAF classes. After the architecture is agreed, scope
new methods as separate correctness-first increments with primary-standard references,
positive/negative independent reference cases, provenance, dimensional/currency/date
controls, coverage reconciliation and human accounting review:

- PCAF: use-of-proceeds structures; securitizations/structured products; sub-sovereign debt.
  Each needs its own contract and valuation/attribution rules, not a generic denominator.
- ESRS/XBRL: requirements-level coverage matrix and legally applicable profile decision;
  revised-standard support distinct from taxonomy/ESEF availability; then bounded facts,
  dimensions and validation/formula scope. No claim of complete regulatory reporting merely
  because additional numeric tags are emitted.

Default proposal: finish green architecture foundations, then schedule these as separately
approved feature milestones. Do not interleave novel accounting math with mechanical moves.

## Approval recorded

The user approved the target tree, dependency rules, baseline repairs and bounded migration
order. The read-only audit made no source changes. Baseline repair is tracked separately
in [the implementation ledger](../refactoring/BASELINE_REPAIR.md); production file moves
must not start until all required checks pass.


### Larger user-authorized increment: 4d plus 5a

The user requested a slightly larger next milestone after inventory. Energy 4d
was fully verified (1,177 normal backend cases plus the full frontend suite) and
committed as `5826ac1` **before** classification changes. Step 5a then independently
passed 1,228 normal backend cases and full frontend gates. This is two verified
checkpoints, not a merger of unchecked domains. Classification 5b–5d and all later
rows remain pending. No additional mandatory runtime layers were introduced.


### Classification 5b completion

Memory/review/evaluation policies and their JSON/CSV/JSONL adapters completed as
one cohesive, independently verified checkpoint: **1,412 normal backend tests**,
including 8 real PostgreSQL cases, plus the full frontend gates. The review domain
requires an explicit timestamp; legacy/API/CLI boundaries provide defaults. Existing
partial-memory-on-error and mutable audit behavior is documented, not presented as
transactional or immutable lineage. Pipeline orchestration/consumer contracts (5c)
and provider/remaining ledger adapters (5d) remain pending. See REVIEW.md above.


### Classification completion: 5c and 5d

User requested increased pace/scope. The pipeline (5c) passed its full gate and
was committed as `177c386` (1,445 normal backend cases) before the provider/ledger
adapter move (5d), which passed 1,487 normal cases. Each includes 8 actual restricted-
role PostgreSQL tests and all frontend/build/browser gates. **Classification steps
5a–5d are complete**, with temporary compatibility APIs retained. Only the actual
one-operation Classifier port was added; no repositories/use-case/shared wrappers.
Next remains planning steps 6a–6b; no planning or standards work was bundled here.


### Planning 6a completion

Planning model and pathway math ownership is complete in `planning/domain`, with
exact old-module aliases and direct API/CLI imports. It adds no application wrapper
or unused port. Each supported Python version (3.11, 3.12, 3.13) passed **1,645 full
pytest cases**, including eight actual PostgreSQL isolation cases, followed by all
frontend/API/build/browser and wheel gates. Step 6b remains pending at this commit.
See [PLANNING_PATHWAYS.md](../refactoring/PLANNING_PATHWAYS.md).


### Planning 6b completion and stopping point

The target values/policy and JSON/CSV/Markdown adapter are separated. Just the
existing Check/Level values moved to `shared/validation.py`, removing planning's
disclosure dependency without duplicate models or an application wrapper. All
three supported Python versions passed **1,664 full pytest cases**, including eight
actual PostgreSQL cases each, plus the complete API/frontend/build/browser and
fresh-wheel gates. Original per-version captures were not regenerated. **Planning
6a–6b is complete; 7a is next.** No PCAF, revised-standards, taxonomy/mapping or
coverage work was bundled. See [PLANNING_TARGETS.md](../refactoring/PLANNING_TARGETS.md).


### Required closure and evidence policy

The user confirmed that shims, large pending modules and mixed test layout are
expected only mid-refactor. Step 13 **must delete** the old compatibility modules
after consumer migration; merely leaving permanent deprecations does not pass.
Remaining `io.py`/`importers/` adapters are explicit Step 13 work. Step 15 must
finish the mirrored test layout with no flat `tests/test_*.py` remaining, while
retaining all correctness/security assertions. See the concrete
[completion checklist](../refactoring/COMPLETION_CHECKLIST.md).

Generated logs, JUnit and verification JSON are no longer tracked. Keep concise
milestone summaries and authoritative fixtures; use CI artifacts or ignored local
output per [evidence policy](../refactoring/EVIDENCE_POLICY.md). This cleanup does
not rewrite historical commits or alter reference data.


### PCAF 7a completion

Explicit schemas.v1/v2, isolated historical v1 arithmetic and a direct typed version
dispatcher are complete. The intentional public pcaf package facade preserves v1;
the root pcaf_v2 module is alias-only and must be deleted at Step 13. Remaining v2
methods/coverage/template reading stay together in the explicitly transitional
`pcaf/_v2.py` until separately gated 7b–7d; they are not claimed as fully migrated.
All three supported Python versions passed **1,853 full pytest cases**, including
eight actual PostgreSQL tests each, plus API/frontend/browser, factor and installed-
wheel gates. No methodology coverage changed. Raw verification output is ignored
or published as CI artifacts, not tracked. See
[PCAF_SCHEMAS.md](../refactoring/PCAF_SCHEMAS.md). Next is **7b, valuation policy**.


### PCAF 7b completion

The existing valuation component checks, denominator arithmetic and asset/listing/
valuation-date boundaries now live in a pure standard-library domain module.
Existing Pydantic methods delegate through one read-only structural input contract;
there is no duplicate model layer or new financial rule. FX/perimeter orchestration,
attribution/estimation, template I/O and snapshot locking are unchanged, not claimed
as migrated by this step. All three supported interpreters passed **2,054 full
pytest cases**, including eight real PostgreSQL cases each, plus exact frozen
contracts, API/frontend/browser, factors and fresh-wheel gates. Raw evidence remains
ignored or separately archived, not tracked. See
[PCAF_VALUATION.md](../refactoring/PCAF_VALUATION.md). Next is separately gated
**7c, attribution/estimation**; Step 13 shim deletion and Step 15 mirrored-test closure
remain mandatory.


### PCAF 7c completion

Existing reported/physical/economic/building/vehicle/Scope 3 estimation formulas and
evidence-derived scores now live in `pcaf/domain/estimation.py`; existing uncapped
ratios, ordered financial warnings, negative-equity/no-allocation and direct/vehicle
branches, Scope 3 attribution and separate sovereign supplements live in
`pcaf/domain/attribution.py`. Parsed-type dispatch and explicit FX conversion stay
in the existing adapter. No new model layer, financial method or coverage was added.
All three supported interpreters passed **2,288 full pytest cases**, including eight
real PostgreSQL tests each, plus byte-identical API contracts, frontend/browser,
factors and fresh-wheel gates. The CI evidence repair remains intact, and delivery
uses a deletion-aware Git bundle/patch rather than ZIP overlay alone. See
[PCAF_METHODS.md](../refactoring/PCAF_METHODS.md). Next is separately gated **7d**:
remaining orchestration, template adapter and snapshot use cases. That work is not
claimed complete here; Step 13 shim deletion and Step 15 mirrored-test closure remain
mandatory. Raw verification output stays ignored or separately archived, not tracked.


### PCAF 7d completion

PCAF calculation dispatch, one-exposure disclosure/trace assembly and portfolio
aggregation now have separate application owners. Pinned coverage metadata has one
pure owner; the unchanged bundled templates have a file adapter. Snapshot calculate,
save, list and read workflows use one consumer-owned storage contract; the SQLAlchemy
adapter retains caller-owned session/tenant context, unique-key/savepoint handling
and commit order. The user separately authorized prerequisite `8b3b6f6`, which fixes
a verified SQLite outer-transaction defect without hiding it inside the refactor.
The failed rollback assertions were retained and now pass. Existing `_v2` and root
`pcaf_v2` modules are aliases only; actual deletion remains mandatory at Step 13.
All supported interpreters passed **2,328 normal full pytest cases**, including
**11 real PostgreSQL cases** each, plus API byte comparisons, frontend/browser,
factor integrity and fresh-wheel/snapshot contracts. **PCAF 7a–7d is complete** for
existing functionality, not expanded methodology coverage. See
[PCAF_ORCHESTRATION.md](../refactoring/PCAF_ORCHESTRATION.md) and
[PCAF_ATOMICITY.md](../refactoring/PCAF_ATOMICITY.md). Next is separately gated
**8a, disclosure report models/metrics**. Later persistence/API work, pending large
modules, actual Step 13 shim deletion and Step 15 mirrored-test closure are not
claimed complete. Raw verification output remains ignored or separately archived.


### Completed gate 8a: disclosure report models and metrics

Canonical mutable report values now live in `reporting/domain/models.py`; pure
inventory-to-disclosure metrics and absent-category lookup live in
`reporting/domain/metrics.py`. Legacy disclosure class imports remain identical
aliases; API/CLI/XBRL type consumers use canonical owners. Readiness/basis,
framework table assembly, input validation and rendering remain unchanged for
later gates. No XBRL methodology/taxonomy/compliance expansion is included.

Pre-edit references cover 236 complete ESRS/ISSB reports per interpreter, rendered
formats, metrics, errors and genuine old pickles. The full suite passes **2,614
tests on each of Python 3.11/3.12/3.13**, including **11 real PostgreSQL cases**
each; wheel, API-byte, factor and complete frontend/browser gates also pass.
Python 3.13 SQLite ResourceWarnings remain visible, not suppressed. See
[DISCLOSURE_MODELS.md](../refactoring/DISCLOSURE_MODELS.md) for preservation and
verification details. Next is separately gated **8b, disclosure readiness**.
8c/8d catalog/export/validation, pending large modules, actual Step 13 compatibility
module deletion and mandatory Step 15 flat-test closure remain unfinished.


### Completed gate 8b: disclosure readiness and basis

Pure readiness/energy/Category 3/factor-edition checks now live in
`reporting/domain/readiness.py`; basis-of-preparation policy lives in
`reporting/domain/basis.py`. Root disclosure helper names are exact aliases.
The current-period stable severity sort and prior/base energy-check append order
are preserved, as are every check code/severity/message and basis paragraph.
Table assembly, validation and rendering remain unchanged for later ownership work.

Pre-edit references freeze 272 complete/helper cases per interpreter and exercise
all 20 existing check codes. All 12 original disclosure functions are preserved
by executable-AST comparison after move/name normalization. Full gates pass
**2,898 tests on each Python 3.11/3.12/3.13**, including **11 real PostgreSQL cases**
each; API bytes, wheel, factor and complete frontend/browser gates also pass.
Python 3.13 SQLite ResourceWarnings remain visible, not suppressed. See
[DISCLOSURE_READINESS.md](../refactoring/DISCLOSURE_READINESS.md).
Next is separately gated **8c, profile/mapping catalog**; 8d export/validation/
bundling, other pending large-module migrations, actual Step 13 shim deletion and
mandatory Step 15 flat-test closure remain unfinished. XBRL coverage is unchanged.


### Completed gate 8c: pinned profile and mapping catalog

The existing in-memory catalog now has one canonical owner in
`reporting/domain/xbrl_catalog.py`: frozen Mapping values, exact profile selection,
35 ordered mappings, 25 currencies, pinned package/UTR metadata and honest partial-
export boundaries. Root `xbrl_catalog.py` is aliases only and still requires actual
Step 13 deletion. Exporter/API/verification-script consumers use the canonical
catalog; their executable logic is unchanged. No new taxonomy or filing coverage.

Pre-edit references cover 66 downstream cases per interpreter, 45 exact taxonomy
rejections, 35 genuine old mapping pickles, catalog order/metadata and HTTP response
bytes. The complete catalog AST is unchanged except added docstrings. Full gates
pass **3,056 tests on each Python 3.11/3.12/3.13**, including **11 real PostgreSQL
cases** each; wheel, API bytes, factor and complete frontend/browser checks pass.
Python 3.13 SQLite ResourceWarnings remain visible, not suppressed. See
[XBRL_CATALOG.md](../refactoring/XBRL_CATALOG.md). Next is independently gated
**8d, export/validation/bundle use cases and adapters**. Pending large-module work,
Step 13 actual shim deletion and Step 15 remaining-flat-test closure stay open.


### Completed gate 8d and disclosure/XBRL phase 8a–8d closure

Remaining report construction, rendering and XBRL responsibilities now have
canonical owners: pure coverage/preflight/fact planning, report/export application
workflows through consumer-owned writer/validator/evidence ports, concrete XML/
bounded-subset-validation/JSON/ZIP adapters, and explicit composition wiring.
All three old reporting roots are aliases only. API/CLI/verification consumers use
canonical owners, with no remaining production dependency on those shims.

Full gates pass **3,128 tests on each Python 3.11/3.12/3.13**, including **11 real
PostgreSQL cases** each; whole-phase fresh-wheel contracts, API bytes, factor and
complete frontend/browser checks pass. Phase 8a–8d adds 800 tests without removing
old references. Exact outputs/errors/CLI, arithmetic and artifact payloads are
preserved; the source-first adapter boundary and bundle ordering have independent
port tests. Python 3.13 SQLite ResourceWarnings remain visible, not suppressed.
See [DISCLOSURE_EXPORT.md](../refactoring/DISCLOSURE_EXPORT.md).

**Report models/metrics; readiness; profile/mapping catalog; export/validation/bundle
use cases and adapters are complete for existing functionality.** This is not
methodology/taxonomy/filing expansion, and no live independent Arelle execution is
claimed. Next is separately gated **9a, identity/security domain policies and
consumer-owned boundaries**. Other pending large modules, actual Step 13 shim
removal and mandatory Step 15 remaining-flat-test closure remain unfinished.

### Completed gate 9a: identity/security policies and consumed boundaries

Existing identity rules now have a canonical `identity/domain` owner: email
normalization, opaque-token digests, fixed-window rate values, replay-aware TOTP
matching, recovery-code consumption, action expiry/availability, identity-mail
configuration and exact message content. Immutable results separate decisions from
ORM mutation. Clock, explicit-time TOTP and read-only mail configuration Protocols
are minimal, consumed boundaries; policy imports no HTTP, ORM, settings, concrete
crypto, ambient time or network adapter. No speculative delivery/repository ports.

The API delegates these decisions but retains its HTTP mapping, transactions and
concrete dependencies for separately gated 9b/9c. Password KDFs, auth/session/MFA
middleware and handlers, operator provisioning, outbox leases/retries and supplier
mail events preserve their existing executable behavior. Database schemas, RLS,
cookies, routes and supported functionality do not expand.

Before edits, all three interpreters captured 109 synthetic boundary cases; a
pristine baseline snapshot also captured ten DTO schemas, 19 signatures, routing
constants/dummy hash and a genuine old digest pickle. New independent policy and
architecture tests supplement these frozen references; prior assertions/fixtures
remain unchanged. See [IDENTITY_POLICIES.md](../refactoring/IDENTITY_POLICIES.md)
for editing ownership, security-preservation details and verification results.
Next is separately gated **9b, identity application use cases**. Concrete security/
mail adapters (9c), other pending large modules, Step 13 actual shim deletion and
Step 15 remaining-flat-test closure are not claimed complete.

### Completed gate 9b: identity application use cases

Identity login/logout/session/event, MFA/password, verification/recovery/activation,
registration/membership/invitation/deactivation and operator-provisioning workflows
now live in `identity/application/{sessions,enrollment,recovery,provisioning}.py`.
Small shared helpers retain current-user/password checks and commit-before-cookie
issuance. Immutable commands, failure categories and consumed ports keep HTTP/ORM/
concrete crypto/ambient time/randomness out of application modules.

The existing API DTOs, route declarations, middleware/access gate and CLI parser
remain wired. Explicit API-local store/composition/error bridges retain original
SQL locks/version guards, transaction scopes and legacy crypto/mail implementations;
these are not completion of 9c or canonical persistence/API closure. Settings remain
live. No identity feature, database schema, RLS, cookie or public API contract change.

Pre-edit references on all three interpreters cover 24 complete HTTP/SQLite workflow
scenarios, 81 responses/operator outcomes and persisted security/mail/audit effects.
Independent port/failure tests and real bridge rollback/tenant tests supplement those
frozen references. The hardening suite moved byte-for-byte to integration/identity;
registration helpers now have a shared support owner instead of cross-test imports.
See [IDENTITY_APPLICATION.md](../refactoring/IDENTITY_APPLICATION.md) for ownership,
transaction rules and complete verification results. Next is independently gated
**9c: concrete security/mail adapters**. Other large modules, canonical persistence/
API closure, actual Step 13 shim deletion and Step 15 remaining-flat-test closure
are not claimed complete.

### Completed gate 9c: concrete identity security/mail adapters

The separately gated concrete KDF/Fernet/pyotp/SMTP extraction follows 9b; see
[IDENTITY_ADAPTERS.md](../refactoring/IDENTITY_ADAPTERS.md). Native adapters import
no API, HTTP or ORM code. The outbox SQL/CAS/retry/audit worker remains a temporary
API owner for canonical persistence/API closure in Steps 11/12. This is not final
composition or Step 13 shim deletion, and Step 15 mixed-test closure remains required.

### Completed gate 10a: supplier allocation policy

Existing supplier annual allocation eligibility, lineage-head/replacement guards,
arithmetic and trace construction now live in `suppliers/domain/`, without HTTP,
ORM, service or ambient I/O dependencies. Staged interface reads and approval-token
payload/version binding remain in the API bridge; submission/review, apply/reverse,
transactions and evidence/scanner implementations have not moved wholesale.
See [SUPPLIER_ALLOCATION.md](../refactoring/SUPPLIER_ALLOCATION.md) for ownership,
frozen pre-edit references, original-test/helper relocation and preservation gates.
10b/10c, canonical persistence/API closure, actual Step 13 shim deletion and Step 15
remaining-flat-test closure remain required.

### Completed gate 10b: supplier application orchestration

Request lifecycle, portal submission/review/read and reviewed incorporation preview/
apply/reversal now use consumed, adapter-independent supplier application ports.
Explicit original commit/event/flush ordering remains; tenant/security capability
binding and remaining evidence transports stay with their current API owners.
Temporary borrowed-session/composition bridges do not close canonical persistence,
transport, concrete evidence/scanning or mixed-test layout. See
[SUPPLIER_APPLICATION.md](../refactoring/SUPPLIER_APPLICATION.md) for scope, frozen
pre-edit references and failure-boundary guarantees. Independently gate 10c next;
Steps 11/12 and actual Step 13 compatibility deletion remain mandatory.

### Completed gate 10c: supplier evidence/scanner adapters

Canonical byte validation/decryption and private ClamAV-compatible file/process
invocation now live in infrastructure; upload/withdraw/clean-download/listing
orchestration lives in supplier application code. Existing 9c Fernet and SMTP
adapters are reused, not duplicated. Scanner/outbox SQL workers remain pending
canonical persistence in Step 11; capability binding/transport and final composition
remain Step 12. See [SUPPLIER_ADAPTERS.md](../refactoring/SUPPLIER_ADAPTERS.md) for
frozen pre-edit references, exact effect ordering and remaining ownership. Step 13
must actually delete superseded shims/entry modules; Step 15 must close remaining
flat tests. Neither is waived by completing this gate.

### Completed gate 11a: canonical SQLAlchemy persistence foundations

The mapped schema/registry, tenant session listeners and binding, engine/additive
initialization/backfill, and existing RLS installation/runtime checks now live in
`infrastructure/persistence/sqlalchemy/`. Old `api/db.py` and `api/rls.py` are
identity-preserving aliases only, not duplicate implementations. Existing PCAF
storage now imports canonical models without API feedback. See
[PERSISTENCE_FOUNDATIONS.md](../refactoring/PERSISTENCE_FOUNDATIONS.md) for schema/
transaction preservation, qualification-only diagnostic signature handling and
historical pickle references. 11b repositories/worker persistence and 11c service
orchestration remain separately gated; Step 12 composition/transport, actual Step 13
compatibility deletion and Step 15 mixed-test closure remain mandatory.


### Completed gate 11b: consumed repositories and native persistence workers

Identity/supplier/evidence query/staging implementations now live in native
SQLAlchemy repositories consumed through temporary inherited API composition
facades. Identity throttle/action/audit/session-revocation persistence and supplier
helper lookups/event/version/snapshot staging delegate inward. Native outbox and
scanner workers own the original transaction/lease/retry/audit/version sequences,
with explicit clocks and external-operation callbacks instead of API/Settings/
Service imports. Existing helper patch seams remain live at composition only.

See [PERSISTENCE_REPOSITORIES_WORKERS.md](../refactoring/PERSISTENCE_REPOSITORIES_WORKERS.md)
for genuine pre-edit references, preserved effect sequencing and native/real
PostgreSQL checks. 11c remains a separate service orchestration/persistence closure
gate; 12 transport/configuration/composition, **actual deletion** of temporary
facades/old modules/root shims at 13, and mixed-test closure at 15 are not waived.
No schema migration or additional accounting method/coverage is introduced.


### Completed gate 11c: workspace use cases and Service persistence closure

Consumed inventory/classification/review/export/retention/demo/reporting workflows
now live in `workspace/application/`, with explicit minimal row/store/external-
operation contracts. Remaining Service/router SQL, staging/serialization, memory,
audit, aggregate, history protection and retention persistence now live in native
SQLAlchemy workspace repositories; CSV temporary-file cleanup has its own file
adapter. The Service is not relocated as a native monolith: it is a temporary live
configuration/DTO adapter invoking the extracted use cases. No arithmetic policy,
schema migration or accounting method/coverage is added. See
[SERVICE_ORCHESTRATION.md](../refactoring/SERVICE_ORCHESTRATION.md) for frozen pre-edit
SQL/effect/results, conditional settings-read preservation, native/real PostgreSQL
checks and truthful remaining ownership. Step 12 HTTP/configuration/composition,
**actual** Step 13 Service/old entries/root shim/alias deletion and Step 15 mixed-
test/harness closure remain required. Root transitive dataset adapter imports are
explicitly guarded as temporary, not passed off as complete import isolation.

### Step 12a: consumed feature-owned HTTP transport contracts

All 50 existing HTTP DTOs (including embedded identity/supplier/XBRL inputs) now
have actual owners in `interfaces/api/schemas/`, consumed directly by existing
handlers, projections, management and supplier composition. Explicit temporary
historical exports retain class identity/pickle loads until **actual Step 13
deletion**, not duplicate implementations. Genuine pristine-11c references freeze
both JSON-schema modes, signatures, historical pickles and 639 dual-input wire/
error/default/coercion scenarios before extraction. See
[HTTP_TRANSPORT_DTOS.md](../refactoring/HTTP_TRANSPORT_DTOS.md) for ownership,
constraints, verification and the intentionally separate schema-safe documentation
gate. **12b configuration/middleware and 12c thin feature routers/composition remain
separate gates**; no schema migration/accounting coverage is added. Known root
facade dataset feedback remains explicit Step 13 debt; Step 15 mixed-test closure
is still mandatory.

### Step 12b: consumed configuration and middleware owners

Settings/environment/demo-rule configuration now lives in `infrastructure/system/`;
security-header, demo-limiter, authentication and evidence-body transports live in
`interfaces/api/middleware/`. The real app consumes those classes directly. The
original authentication session scope, lookup/projection and in-scope state-write
sequence now have a native SQLAlchemy adapter, injected through minimal structural
effect/configuration/state contracts without native API feedback. Old Settings/
protection exports are aliases; old auth/body classes are constructor-only bridges,
not second middleware algorithms. Existing patch seams remain live at temporary
composition. See [CONFIGURATION_MIDDLEWARE.md](../refactoring/CONFIGURATION_MIDDLEWARE.md)
for genuine pre-edit references, preserved settings/request/order semantics and
verification limits. **12c thin routers/dependencies/final composition is still a
separate gate**, and Step 13 must **actually delete** these constructors, modules,
shims/aliases after consumer migration and deliberate pickle guidance. Root facade
import closure, Step 14 frontend ownership and Step 15 mixed-test/harness closure
remain required. No schema migration or new accounting method/coverage is included.

### Step 12c: thin native feature routers and the consumed composition root

All 68 HTTP operations (67 handlers) now belong to eleven native
`interfaces/api/routes/` feature factories. A single `bootstrap.create_app` composes
them with native dependency/error/static owners and the existing adapters/use
cases; both lazy ASGI import paths export that same factory. Docker's source
entrypoint and OpenAPI generation consume the native entry. The real app no longer
uses the three old router factories, and native routes import neither old API nor
Settings/bootstrap and issue no SQL/transaction/file-read calls. The original
session/upload/capability, construction/middleware/route order, exceptions, schema
and SPA/lazy lifecycle behavior remain independently referenced. See
[ROUTING_COMPOSITION.md](../refactoring/ROUTING_COMPOSITION.md).

This completes Step 12's separately gated transport/configuration/router assembly
moves, **not Step 13 deletion or total facade/import closure**. The explicit old
Service and identity/supplier effect providers are still temporary, consumed
compatibility composition, not claimed pure/canonical final adapters. Step 13 must
migrate/close their remaining implementation/consumer/importer/root feedback and
**actually delete** old app/error/router/constructor/module/alias bridges, with
public import/pickle guidance. No permanent shims, schema migration or additional
accounting coverage are authorized. Step 14 frontend ownership and Step 15 actual
mixed-test/harness/lifecycle closure stay mandatory.

### Step 13a: first actual deletion — root activity/result I/O

Activity CSV input, result CSV output and in-memory JSON encoding now have consumed
owners in `infrastructure/files/{activities,results}.py` and
`infrastructure/serialization/json_output.py`. All six existing consumer files use
those owners directly and **`io.py` is actually deleted**, with negative source/
installed-wheel imports rather than a replacement alias. Existing executable
algorithms/formats/errors and every migrated test assertion remain unchanged;
genuine pre-edit byte/error/iteration references retain the one real Python-version
JSON TypeError difference. Old function-object pickles deliberately fail rather
than silently remap, with trusted-code import migration guidance in
[IO_CLOSURE.md](../refactoring/IO_CLOSURE.md).

**Step 13 is started, not complete.** Provider importers, thin CLI/facade/entrypoint
and remaining Service/identity/supplier/native adapter/consumer/root import closure,
then actual remaining compatibility-module/constructor/alias deletions still need
independent gates. The remaining flat mixed tests require Step 15 ownership closure;
no accounting/data/schema change, release publication or permanent shim is added.

### Step 13b: actual provider-package deletion and canonical local-file owners

AIB/DESNZ/EEA/USEEIO adapters now live in
`infrastructure/files/factor_importers/`; the whole old `importers/` package and
four child paths are **deleted**, not aliased. CLI/six existing test consumers and
README/methodology source links migrate; the optional `openscope[importers]` extra
remains. Complete-module executable AST preservation and genuine pre-edit synthetic
reports/workbooks/CLI byte/error references protect provider interpretations,
provenance, year/mix/reconciliation/upstream policies and finally-close boundaries.
Old callable/report pickles deliberately fail with the removed imports; see
[PROVIDER_IMPORTERS.md](../refactoring/PROVIDER_IMPORTERS.md) for explicit trusted
migration and limits. Existing infrastructure D/ANN applies without exemptions.

**This completes only 13b, not Step 13.** Thin CLI/facade/entrypoints, root dataset
feedback, remaining Service/identity/supplier/native adapter/effect/consumer closure
and actual remaining shim/constructor/module/alias deletions need independent gates.
No schema, accounting method/coverage, factor asset, published release or mixed-test
closure is bundled. Step 14/15 ownership and harness/lifecycle work remain mandatory.

### Step 13 final closure: actual deletion and explicit feature/effect assembly

[STEP13_CLOSURE.md](../refactoring/STEP13_CLOSURE.md) supersedes the historical
pending Step 13 bridge promises above. After separately gated actual I/O/provider
removal, native CLI feature/operator entries and explicit lazy library conveniences
close root dataset-import feedback. Workspace transport is a six-handle feature
graph, not a renamed Service or dynamic/mixin facade. Identity/supplier contexts
borrow actual transactions and native effects; mail/scanner operators compose native
lease workers. There is no production legacy ModuleType/sys.modules feedback or
HTTP-to-application-to-HTTP reverse mapping.

The remaining required root/classification/factor-registry/PCAF/reporting entries
and **the whole old `api/` package** are actually deleted. Source/fresh-wheel guards
require 49 enumerated old package/module paths to fail; previous provider-child
guards remain. Real feature packages and the intentional small root public library
API remain. Old Python object/import/constructor compatibility is deliberately
broken with explicit migration/release guidance; stored financial/accounting/data
interpretation and versioned PCAF history are not reinterpreted to load pickles.

Existing numerical/wire/transaction/resource fixtures remain byte-identical.
Intermediate tests promising shim/pickle/constructor presence become explicit
absence/native-boundary checks; the external retirement manifest records them.
Native owner CI/docs/type/full-Python/PostgreSQL/browser/installed-wheel and delivery
reconstruction gates are retained. Step 14 frontend ownership and **Step 15 actual
mixed-test/harness/resource/lifecycle closure remain mandatory**; neither is inferred
from source deletion, test-file relocation or browser success. No publication,
push, hosted CI or deployment claim is made by local gates.

### Step 14a: shared frontend boundaries and inventories

[FRONTEND_INVENTORIES.md](../refactoring/FRONTEND_INVENTORIES.md) records the bounded
shared API/auth/theme/format/chart ownership and actual inventory transport/state/
presentation/route extraction. The previous generated schema moves byte-for-byte
with its generator/CI/exclusion consumers. Core/shared do not depend on features;
presentation receives values and emits intent, not HTTP or feature-store access.
Inventory state is per route; the upload shell retains shared activity/ledger busy/
error behavior rather than changing classification during an inventory gate.

Global strict app/test TypeScript and Angular template checks follow green pristine
probes. Real semantic ESLint covers the migrated owners; AST import boundaries
cover the whole app, with negative controls. Other feature pages and remaining
non-inventory aggregate HTTP methods remain explicitly transitional and must be
removed through **14b–14i**, one feature per gate. **Step 15 remains mandatory**,
including actual mixed-test/harness/framework/resource/lifecycle closure. No
backend/API/schema/accounting change or expanded coverage is bundled. The external
delivery report records observed gates and exact source/artifact identity.


### Frontend factors 14b

Step 14b extracts the actual factor endpoint/generated model aliases, route-scoped
search state, provider-free catalog presentation and thin lazy route under
`features/factors`. The old page, core factor aliases and aggregate factor method
are deleted, not shimmed. The existing classification review spend-factor consumer
uses the native factor transport without changing its review behavior. Independent
preflight contracts preserve request omissions, page size, completion-order/error
semantics, null-versus-zero gas rendering and source provenance. Semantic lint and
AST boundary controls expand to the real factors owners. See
[FRONTEND_FACTORS.md](../refactoring/FRONTEND_FACTORS.md) and the external observed
acceptance report. Steps **14c–14i and 15 remain mandatory**, separately gated; no
accounting/schema/provider or lifecycle-policy change is bundled.


### Frontend classification 14c

Step 14c gives classification its native seven-method HTTP client and generated
wire aliases, browser reviewer-storage adapter, route-scoped review orchestration,
pure review presentation and thin route effects/navigation. Ledger form presentation
and the mixed upload route's actual shared busy/error orchestration are extracted
without taking inventory transport/form ownership away from inventory. Cross-feature
edges are explicit and narrowly guarded; no old review/upload page or aggregate
classification forwarding method remains. Independent contracts first passed against
the pushed, hosted-green Step 14b source before extraction. See
[FRONTEND_CLASSIFICATION.md](../refactoring/FRONTEND_CLASSIFICATION.md) and the external
observed acceptance report. Steps **14d–14i and 15 remain mandatory**, independently
gated. No financial/schema/provider/security or new lifecycle policy is bundled.
### Frontend planning 14d

Step 14d gives planning a native three-method HTTP client and generated model
boundary, route-scoped scenario/simulation state, native browser persistence and
target-download effect adapters, service-free pathway/targets presentation and a
thin route/theme/navigation container. Both old root files and aggregate planning
methods/core aliases are removed; the remaining aggregate is disclosure-only until
14e. The original inventory-selection, draft/default/edit, simulation/demo/error,
chart/table/readiness and object-URL lifetime behavior is retained. No broader
cancellation, result-invalidation or JSON-validation policy is hidden in this move.
Thirty independent contracts passed against unchanged Step 14c before extraction.
See [FRONTEND_PLANNING.md](../refactoring/FRONTEND_PLANNING.md) and the external
observed acceptance report. Steps **14e–14i and 15 remain mandatory**, independently
gated; this does not add accounting methods, provider coverage or backend changes.

### Frontend disclosure 14e

Step 14e gives disclosure native GET/export transport and models, per-route query/
report/selection state, service-free report/inputs/readiness/basis presentation and
thin route effects/navigation. The original report latest-input unsubscribe effect,
query omission/zero rules, comparative formatting, current-query export URLs and
selection reset/finally lock remain intact. The root disclosure page and exhausted
aggregate API service/contracts file are removed, not forwarded; Meta/DemoOut have
native runtime models with a runtime transport type-import-only change. Planning
E1-4 and XBRL tagging remain with their separately gated owners. Thirty independent
contracts passed before extraction. See
[FRONTEND_DISCLOSURE.md](../refactoring/FRONTEND_DISCLOSURE.md) and the external
observed acceptance report. Steps **14f–14i and 15 remain mandatory**, independently
gated; no accounting/provider/schema/security or broader lifecycle policy is bundled.

### Frontend PCAF 14f

Step 14f extracts the actual PCAF wire models and HTTP requests, route-scoped
editor/template/calculation/saved-snapshot state, provider-free presentation and
thin lazy route into `features/pcaf`. The old root page is deleted, not forwarded.
Twenty-six independent behavior contracts passed before extraction, including
schema-version rejection, view-only legacy, immutable save versus calculate and
exact submitted-input downloads. Native ownership tests and whole-tree boundary
controls supplement the unchanged assertions. Request/lifecycle race semantics
are preserved, not opportunistically fixed. See
[FRONTEND_PCAF.md](../refactoring/FRONTEND_PCAF.md) and the external observed
acceptance report. **14g suppliers, 14h tagging, 14i workspace and 15 remain
mandatory**, independently gated. No accounting, coverage, schema, dependency,
backend or security policy change is bundled.

### Frontend suppliers 14g

Step 14g moves the supplier workspace and private portal into native supplier
models/HTTP, browser/capability adapters, route-scoped orchestration, service-free
presentation and thin lazy route composition. Both old root pages are actually
deleted. The workspace reuses native inventory transport; the portal capability
stays per-route/in-memory and is passed explicitly to stateless portal HTTP calls.
Existing review/version binding, evidence/quarantine, preview/apply/reversal,
immutable-snapshot warnings, URL scrub and callback/lifecycle policies are retained.
Fifty-seven independent contracts passed before extraction; native-owner tests,
whole-tree boundaries and full source-preservation checks supplement them. See
[FRONTEND_SUPPLIERS.md](../refactoring/FRONTEND_SUPPLIERS.md) and the external
observed acceptance report. **14h tagging, 14i workspace and 15 remain mandatory**,
separately gated. No accounting/coverage/backend/schema/dependency/security policy
or broader lifecycle cleanup is bundled.

### Frontend tagging 14h

Step 14h moves the original tagging/XBRL page into native catalog/coverage/
validation/download transport and models, a browser download adapter, per-route
form/fingerprint/sequence state, a service-independent view and a thin route.
The exhausted root page is deleted. Existing inventory transport is reused; all
route guards, backend XML/mapping/taxonomy/validation code and generated API bytes
remain unchanged. Thirty-seven independent tests passed against the original page
before extraction; nine owner tests and source/template preservation checks retain
optional parameter encoding, ETS conversion, coverage sequencing, stale gates,
download effects and original races/caveats. See
[the ownership ledger](../refactoring/FRONTEND_TAGGING.md) and the release report
for observed acceptance. **14i workspace and 15 remain mandatory separate gates**.
No new accounting method, taxonomy coverage, filing compliance or security policy
is claimed by this frontend-only extraction.

### Frontend workspace 14i

Step 14i extracts account/member, security/MFA/session and recovery frontend HTTP
owners, original wire shapes, per-route state, service-independent views and thin
routes. All three exhausted root pages are deleted. Shared AuthService remains the
existing session authority; guards/interceptors/route policies and backend security
are unchanged. Recovery fragment assignment/scrub moves intact into a route-local
effect adapter without retaining a second token; the original fire-and-forget Router
effect is supplied by route composition rather than state. Fifty-eight independent
tests passed against original pages before extraction; 15 native-owner tests and
full source/template preservation retain drafts, credential/key/code lifetimes,
raw payloads, explicit recovery completion and original overlap/late callbacks.
See [the workspace ownership ledger](../refactoring/FRONTEND_WORKSPACE.md) and the
release report for actual baselines and observed gates. All planned 14a–14i feature
owner rows are implemented, **not the whole refactor**: Step 15 actual mixed-test,
shared harness, resource/lifecycle, CI and documentation closure remains mandatory
and separately gated. No identity/security policy or accounting coverage is added.


## Step 15 closure — test dependencies and explicit harness ownership

The remaining 29 flat test files and root support compatibility locations are
removed. Implemented shared builders/contracts/framework support replace
sibling-test coupling; source/runtime architecture checks are integration tests,
not in-memory units. Pure units have an independent transitive adapter-import gate.
The original parametrized case inventory and numerical/workflow assertions remain;
only the existing structure guard is strengthened for the final layout.

Application/CLI/export persistence lifetimes and integration-test client/session/
connection/pool ownership are explicit. Resource and unraisable warnings are errors,
not suppressed. The browser harness has one configuration and common implemented
helpers, while public desktop/mobile and authenticated workspace modes retain
separate servers, databases and policies. Supported-Python CI now includes real
PostgreSQL in each complete single-process suite, plus the dedicated PostgreSQL gate.

[Step 15 closure](../refactoring/STEP15_CLOSURE.md) supersedes earlier milestone
statements that left this test/harness/lifecycle work pending. Its exact-revision
external report carries package, archive/patch and reconstruction receipts; local
acceptance is not a hosted Actions or deployment claim. This changes ownership and
resource closure, not calculation methodology or accounting coverage.
