# Gate 11c — workspace Service orchestration and persistence closure

Base: accepted 11b `12ed1dfd3ecf2f7d4804777b712d6a5710b593d2`.
This gate closes the remaining saved-workspace use cases and persistence in the
old Service and its inventory/run router queries. It does not add accounting
methods/coverage, change the mapped schema, or claim Step 12/13/15 completion.

## Consumed ownership, not a relocated Service

`workspace/application/` owns small, consumed use cases:

- `inventories.py`: calculate, project/enrich analytics, stage original result
  evidence, explicit commit; CSV read/create/prune sequence; lookup/delete sequence.
- `classification.py`: name validation, CSV parse, optional classifier readiness,
  tenant memory/pipeline/usage, run stage/commit/prune; review with same mutable
  line/audit/memory transaction; export and original pending-line count; lookup.
- `retention.py`: existing public-demo guard, lazy live cap read, original query/
  delete/conditional-commit sequence and reserved-name policy.
- `demo.py`: file availability, prior/current demo inventories, first matching run,
  original independently committed creation order and scenario parsing.
- `reporting.py`: persisted line/description reconstruction, pathway execution and
  prior/base/current disclosure lookup/build sequence.
- `analytics.py` and `catalog.py`: unchanged result fields, rounding/headline/quality
  projection and search/ranking/filter/slicing respectively, without HTTP DTOs.
- `ports.py`, `callbacks.py`, `errors.py`: only consumed row/transaction operations,
  external read/create/classifier callbacks, live retention configuration view and
  the historical transport-independent NotFound diagnostic.

These modules import neither API, runtime Settings, SQLAlchemy, infrastructure,
FastAPI nor provider adapters. They do not open files or discover environment
configuration. The real application invokes these functions through the temporary
Service facade. There is no new native class named Service or duplicate monolith.
Pure arithmetic/classification/reporting policies still have their earlier owners;
this is workspace workflow ownership, not another calculation implementation.

`infrastructure/persistence/sqlalchemy/workspace.py` owns the consumed borrowed-
session inventory, classification, retention and demo repositories: actual ORM
constructors/serialization/staging, primary-key lookups, review-line selection,
run aggregates, memory read/merge, audit append, listing, history protection,
retention queries/cascade staging and explicit commit operations.

`infrastructure/files/workspace_uploads.py` owns the original temporary-file write/
close/read/finally-unlink mechanics. It has no workflow or configuration policy.

The old Service and workspace router no longer implement SQL queries or session
mutations. Three router persistence blocks delegate inward: inventory listing,
classification-run listing, and protected inventory deletion. Their original
HTTP guard/error/projection behavior remains. Other router/lifecycle code is
unchanged. Query consumers use the repositories, not unused parallel adapters.

## Preserved boundaries and effects

- Same caller-owned tenant-bound Session and mutable ORM instances; no automatic
  session scope, new lock, retry, flush, commit or rollback. Existing TenantSession
  filters/RLS bindings and immutable/versioned mappings are unchanged.
- Inventory: calculation and batch activity reconstruction precede analytics and
  hotspot description enrichment, then original inventory/result constructors and
  explicit commit. CSV cleanup happens before creation. Pruning still happens
  **after** creation committed, not as a newly atomic transaction.
- Run: public-demo name guard precedes parsing; parsing/cleanup precedes LLM readiness;
  memory/pipeline precedes usage serialization, stage, commit, then pruning.
  LLM metadata retains the original model label, counters and **failed-batch list**.
  No live provider calls are needed for tests.
- Review: same run-id/line-id query and `.first()` behavior, no added FOR UPDATE;
  lookup diagnostic before parsing; memory read before factor-ID/clock arguments;
  same policy result, mutable line fields, audit constructors/order, memory merges
  with the original explicit tenant/default key and single caller commit. Failure
  leaves rollback ownership with the caller/session scope.
- Export: no-accepted-lines diagnostic before inventory creation; same source,
  activities/options, separately committed inventory and later pruning; pending
  count retains original needs_review semantics.
- Retention: source != demo and name NOT LIKE Demo:% predicates, descending IDs,
  original offset without a new limit, inventory-before-run reads/deletions and
  commit only when deletions exist. No new accounting/schema/retention policy.
  Disabled retention does not even read demo_max_uploads. Live configuration is
  consumed structurally at the original conditional points, not snapshotted.
- Demo: same unordered inventory reporting-year overwrite and first-run selection,
  same file/check/read/creation sequence, no new transaction bundling, uniqueness
  rule or race fix. Repository materialization precedes the same dictionary build;
  all original SQL/effect traces and persisted demo results remain checked.
- Aggregate: COUNT and SUM(ABS(amount)) grouped by status, not ABS(SUM(amount));
  projection rounding and dictionaries keep their existing interpretation.
- Deletion: public-demo 403 first; state-root/head query before link lookup with
  original OR short circuit, history-protection 409 before inventory lookup, then
  original tenant-visible lookup/delete/cascade/commit.
- Reporting: same prior then base then current lookup/period/build argument order,
  persisted results/descriptions and reporting basis. DTO model validation remains
  at the API projection boundary. Analytics returns dictionaries with exactly the
  original expressions/keys/order/rounding before the original DTO validation.

The existing API helper/class method signatures and decorators remain. NotFound
and _save_upload become true inward aliases; native ownership names are truthful,
not forged `__module__` or signature metadata. Temporary CSV/read/line-factory,
clock, classifier, creation/prune and live configuration seams are composed at the
API boundary. The existing Service identity/lifecycle remains until migration.

## Genuine pre-edit reference and verification

The accepted, untouched 11b Service was executed before production edits on
Python 3.11/3.12/3.13. All produced the same decompressed SHA-256:

`d0983c0644f3891d41ca121b71b51b540fbfafc4b01451dcc2c232dfea0c6f03`

Intentional fixture:
`tests/integration/contracts/fixtures/service-orchestration-before.json.gz`.
It freezes 21 scenarios: factor/meta projections, successful/invalid inventory and
ledger uploads, missing lookups, disabled LLM, review/error/export, pruning/name
protection, demo idempotence/scenario availability, disclosure and pathway output.
Each compares complete results, SQL statement order, commit/rollback events and
surviving inventory/line/run/memory/audit rows. Generated timestamps and temporary
upload prefixes alone are normalized; SQL parameters are not claimed frozen by
this probe. Original SQL predicates/parameters/constructors also have independent
AST preservation checks and real PostgreSQL tests. Prune probes hold strong ORM
references deliberately so Python GC does not vary weak identity-map reload SQL;
SQL traces are not blanket-sorted or otherwise rewritten to hide this behavior.
All 21 cases also pass against an independent pristine 11b reconstruction on each
interpreter. The fixture is never regenerated against extracted production.

Added checks: 21 frozen contracts, 29 native workflow/failure/lazy-configuration
unit cases, 20 architecture/cold-import guards, nine real SQLite persistence/
transaction/partial-failure cases and two real non-owner PostgreSQL classification/
review/memory/audit/aggregate/RLS cases. Existing behavior tests/fixtures are not
rewritten. Existing real PostgreSQL worker/concurrency/quota/history tests remain.

Strict D/ANN is extended to the new workspace namespace and remaining Service
facade; there is no blanket lint/type exemption. The preservation audit checks
original signatures/decorators, unchanged DTO/composition bodies, exact moved
constructor/query/policy/effect sequences and all other baseline files. Raw logs,
JUnit, JSON audits and wheel artifacts remain ignored local or separate CI/delivery
artifacts, never tracked source. Final matrix/apply results are in the milestone
report/evidence, not claimed by the existence of this document.

## Required remaining ownership

**12**: final HTTP DTOs/projections/router ownership, runtime configuration and
composition. Service still supplies live dataset/rule/provider/file configuration
and transport projections; it is explicitly not the final composition root.
Supplier/identity temporary composition facades remain their previously documented
ownership; no unrelated feature-policy closure is claimed here.

**13 must actually delete** the old Service/API entry modules, superseded facades,
root compatibility shims and aliases after migrating consumers and giving deliberate
old-import/pickle break guidance. Native direct imports are inward, but the existing
`openscope` root compatibility package itself still imports four dataset/file adapter
namespace/owner modules before child imports. Cold guards explicitly allow only
that known root set, forbid additional infrastructure adapters in native application
imports, and forbid API/SQLAlchemy/FastAPI/provider imports there. This root issue is
not hidden or described as complete adapter-free transitive isolation; Step 13 must
close it, not retain compatibility indefinitely.

**15**: remaining mixed-test/shared-harness closure. New tests use their owning
unit/integration folders. The existing isolated PostgreSQL fixture is reused rather
than duplicating schema/role lifecycle. Existing flat tests remain unchanged for
that independently gated relocation. No push, hosted CI, deployment, Docker, live
SMTP/provider/antivirus or live Arelle rerun is implied by local verification.
