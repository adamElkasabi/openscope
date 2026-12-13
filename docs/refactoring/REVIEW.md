# Classification memory, review and evaluation — COMPLETE (ADR-001 step 5b)

Baseline `72cf9f5` (classification models/rules). This cohesive checkpoint separates
in-memory policies from memory/review/label files, without changing classification
methods, workflow acceptance rules, calculations or persisted database schemas.

## Ownership and runtime design

| Original surface | Canonical owner |
|---|---|
| MemoryEntry, normalization, lookup/remember | `classify/domain/memory.py` |
| ReviewOutcome, review decisions, spend activities | `classify/domain/review.py` |
| EvalReport, label keys, evaluation arithmetic | `classify/domain/evaluation.py` |
| Supplier-memory JSON read/write | `infrastructure/files/classification_memory.py` |
| Review CSV and audit JSONL read/write | `infrastructure/files/classification_review.py` |
| Label CSV reading | `infrastructure/files/classification_evaluation.py` |

No new Protocols, repositories, use cases, transaction wrappers, duplicate DTOs or
shared modules. Evaluation is included because it consumes the same reviewed
classification records and has the same small file/policy split; its metrics are
not revised. Existing policy remains direct functions/classes.

The canonical review function **requires `now: datetime`**, retaining existing
second-precision ISO formatting and timezone behavior. It never reads the clock.
API and CLI supply UTC time at their composition edges. The legacy review API
retains the optional current-UTC default and delegates to that one policy. A Clock
Protocol is unnecessary for this direct explicit-value boundary.

The pipeline now consumes the canonical in-memory SupplierMemory. API/CLI use
canonical review/activity conversion; CLI composes the explicit JSON/CSV/JSONL
adapters. Existing SQLAlchemy transactions, tenant isolation and persistence remain
in their original owners and are unchanged beyond these direct calls/imports.

## Public compatibility and metadata

- Original memory/review/evaluation modules remain temporary compatibility APIs.
  MemoryEntry, normalization, ReviewOutcome, to_activities, EvalReport and evaluate
  are exact canonical aliases. The historical private `_label` is an alias for
  the now-published canonical `label_key` helper.
- Public SupplierMemory remains one minimal loading-capable subclass with delegated
  load/save methods; all normalization/lookup/remember policy is inherited.
- The review compatibility module supplies only the optional timestamp default
  and lazy file-function conveniences. These wrappers avoid adapter/facade import
  cycles; no duplicate decision engine or file-formatting implementation.
- Constructor/function signatures match **12 original public callables** checked
  against the committed originals. Legacy load/save conveniences remain available.
- Four genuine original pickle types load: MemoryEntry, SupplierMemory,
  ReviewOutcome and EvalReport. New canonical records/reports use canonical module
  paths; public loading-capable SupplierMemory retains its historical path.
- MemoryEntry gains a Python docstring. Pydantic adds **description-only metadata**
  to its model-generated JSON schema; the complete remaining original schema is
  pinned. No validation/config/schema hook was added. Actual exported
  **OpenAPI/generated TypeScript remain byte-identical**.
- The existing review column list is an explicit feature-owned interchange
  contract, aliased by the facade and consumed by the adapter. CSV mechanics and
  status-based file sorting live only in the file adapter, not in shared.

## Behavior and important limitations retained

Supplier normalization remains the existing ASCII/suffix algorithm; it is not a
new international entity-resolution capability. Repeated normalized suppliers
retain last-write behavior. Missing files return empty memory; corrupt JSON,
invalid entries and missing destination parents retain distinct failures.

Review still accepts, overrides, excludes or leaves pending exactly as before.
Known-factor checks apply to override as historically; this migration does not
silently add a new factor/applicability validator to acceptance. Spend activities
still skip pending/excluded/incomplete lines, use absolute amounts and preserve
currency, supplier and price-year behavior.

**Direct review is not an atomic batch.** It updates supplied mutable memory in
row order; an earlier update remains if a later row fails. That existing behavior
is explicitly captured and independently tested, not mislabeled transactional.
The existing API transaction boundary remains at the API/database edge.

ReviewOutcome contains proposed audit records; it does not itself write a file.
Appending JSONL is not tamper-proof evidence. Entries, review outcomes and memories
remain mutable. This checkpoint does not implement immutable evidence lineage,
concurrent file locking, atomic file replacement or organization-wide snapshots.

Evaluation retains original overlap filtering, accuracy, automatic-status coverage,
auto-accept precision, per-category rounding and ordered errors. These metrics
measure the supplied labels, not assurance or a new classification-accuracy claim.

## Preservation and tests

Before editing, captured **71 complete review/error/memory cases** (21 selected,
50 deterministic seeded). Both pure and legacy APIs replay every case: **142**
complete outcome/error checks, including partial memory mutation on later failure.
Also captured normalization/lookups, **5 evaluation cases**, exact review CSV /
memory JSON / appended audit JSONL bytes and label CSV behavior, plus **4 original
pickle types**. The fixture was compacted for reviewability without changing any
captured JSON values, expected file strings or pickle bytes.

Captures are compatibility references, not independent correctness evidence.
Separate hand-calculated tests verify audit before/after attribution, exact explicit
timestamp, fresh memory suggestions, retained references, negative-spend activity
conversion, evaluation denominators/precision/error order and no-I/O policy calls.
Real file tests verify BOM handling, trimmed edits, error origins and distinct
missing/corrupt/invalid files. The legacy optional clock is tested with fixed time.

Preservation manifest (local artifact: `evidence/review/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)) verifies:

- Memory policy, review decisions/activity conversion, evaluation arithmetic and
  CSV/JSONL bodies are AST-identical excluding docs/imports, with the explicit
  timestamp and label-helper naming deltas described above.
- JSON memory load/save bodies are unchanged modulo owning constructor/receiver.
- API/CLI bodies change only direct policy/file composition and explicit UTC time;
  pipeline changes its memory import only.
- **375 earlier test functions** remain, with only the domain-inventory test extended
  to admit the new files and delegate them to strict per-owner source guards.
- **120 protected files** remain byte-identical, including earlier domain policies,
  frontend/examples, reference fixtures, factors/shared, package facade and prior
  contract captures.

Per-owner guards forbid files, resources, frameworks, facades and implicit clock
reads in the new domains. Nine new domain/facade/adapter boundaries import as the
first module in fresh interpreters, and again from the built wheel. The eager
legacy classification initializer is not claimed to be fully decoupled yet.

## Final verification

| Gate | Final result |
|---|---|
| Ruff / format / migrated Google docs and annotations | Passed |
| Strict `mypy src tests` | **159 files, passed** |
| Normal single-process pytest | **1,412 passed in 75.35 s; no failures/errors/skips** |
| Actual restricted-role PostgreSQL tests | **8 passed**, included above |
| Fresh OpenAPI / generated TypeScript | **Byte-identical** |
| Prettier / TypeScript noEmit / production build | Passed |
| Angular unit tests | **13 passed** |
| Public desktop/mobile Playwright | **27 passed** |
| Authenticated workspace Playwright | **5 passed** |
| Factor integrity/provenance manifest | **6 datasets / 9,363 factors, passed** |
| Built-wheel imports / nine cold imports / original contracts | Passed |

Wheel smoke replays all review cases via both APIs, evaluation, exact file bytes,
old pickles and optional timestamp behavior. It additionally verifies API/CLI
canonical identities and reruns prior classification schema/rule/40-line-ledger/
8-pickle contracts. Evidence: evidence/review/ (local artifact: `evidence/review/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Completion boundary

**Step 5b complete. Next: 5c, pipeline orchestration and actual consumer-owned
classifier contracts.** Provider/remaining ledger file adapter migration remains
5d. No speculative interfaces or wrapper classes are authorized just by the stage.

No new live-model calls, customer data handling, accounting methods or reporting
coverage. Reporting-version/transitional/taxonomy/mapping controls and immutable
activity-evidence lineage remain pending. PCAF stays 7 of 10; XBRL remains partial
2024 Set 1, 35 mappings / 20 numeric concepts, formulas disabled and
`filing_compliant=false`. No assurance, revised-taxonomy or filing-compliance claim.
Hosted CI, external Arelle, Docker and deployment were not run. The genuine live
demo on port 8000 was not modified or restarted. Commits remain local/unpushed.


## Subsequent classification completion

Pipeline and adapter checkpoints 5c–5d have now completed, separately gated:
[PIPELINE.md](PIPELINE.md) and [ADAPTERS.md](ADAPTERS.md). Earlier pending descriptions
above are historical. Next is planning; the memory/review behavior is unchanged.
