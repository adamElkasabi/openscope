# Accounting calculator — COMPLETE (ADR-001 step 4b)

Baseline: `2b0b274` (quality-policy leaf). This bounded migration moves the existing
calculator without revising emissions arithmetic, applicability, traces or methods.

## Boundary and compatibility

- Canonical `accounting/domain/calculator.py` owns Calculator, BatchResult,
  CalculationError and the existing upstream naming helper. No extra batch DTOs,
  use-case objects, repositories, Protocols or shared modules were introduced.
- The canonical constructor **requires an explicit FactorReader**. It has no concrete
  registry, dataset/catalog, filesystem, configuration or framework import. The
  existing three-operation reader is reused; explicit empty readers are retained.
- API/CLI calculations use the canonical calculator and already composed registries.
  Batch consumers use the canonical batch value. The root public BatchResult is
  the same canonical object, not a second representation.
- `openscope.engine.Calculator` is the one temporary compatibility subclass. Its
  constructor alone supplies historical sample factors when registry is None and
  forwards configuration to the canonical calculator. It inherits every calculation
  method directly: **no duplicated math, validation or derivation**.
- `openscope.Calculator` remains that public compatibility class. Its signature,
  positional arguments, future-annotation representation, defaults and zero-argument
  usage match the committed original. The root export list is unchanged.
- BatchResult, CalculationError and cat3_kind at the legacy module are exact aliases.
  Genuine pre-migration calculator/batch/error pickles load. New batch/error pickles
  record the canonical module path; the public calculator remains at its old path.
- Working activities, results and batch lists retain existing mutability. This is
  not an immutable calculation/evidence snapshot implementation.

The core is a direct calculator, not a use-case wrapper. Default file loading is
now confined to the public compatibility constructor, not the calculation domain.
Source guards reject concrete registries, infrastructure, files, frameworks and
legacy facades in the core. A runtime test blocks file/resource access and factor
reads while performing an explicit-factor calculation. Parent/root package
initializers outside this slice remain legacy; no whole-package isolation claim.

## Preservation and regression tests

Before implementation, captured **16 complete scenarios**: per-gas AR5/AR6,
pre-aggregated/GWP/provenance warnings, mixed line failures, duplicate IDs, numeric
overflow, unsupported gas, upstream derivation, manual deduplication, dual Scope 2,
method mismatch, yearly edition fallbacks and spend FX/price/missing-data handling.
Every scenario checks results, complete trace order, errors, derived records,
skipped links, success status and source-activity mapping against the old output.
Both the canonical and public constructors run these captures (**32 batch checks**).

The fixture's initial JSON key sorting was corrected to preserve input gas mapping
order, which affects audit trace order. The committed **original** engine was used
to recover that input ordering; all expected values and first-capture pickle bytes
are unchanged. No production arithmetic was adjusted to accommodate the new tests.
An additional introspection check caught and restored the historical postponed-
annotation representation; all gates below were rerun on the final source.

Other tests cover unit/gas/energy/biogenic arithmetic without I/O, duplicate rejection
before reader use, empty-reader handling, fresh mutable batch defaults, activity
identity, existing name conventions, default/positional configuration and old pickles.
The earlier independent accounting references, Category 3 and heat/electricity
regressions remain unchanged and pass in the full session.

Preservation manifest (local artifact: `evidence/calculator/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)): all **seven**
non-constructor calculator methods, three helpers and two dataclass definitions
are AST-identical excluding documentation. Core constructor changes are limited
to requiring the reader and removing its fallback; other assignments are identical.
Four production caller/facade modules change imports only. All **330 pre-existing
test bodies/decorators** are retained except adding calculator.py to the guarded
module inventory. **98 frontend/example/reference/factor/shared/prior-contract
files** remain byte-identical. The new module has its own negative dependency guard.

## Final verification

| Gate | Result |
|---|---|
| Ruff / format / migrated Google docs and annotations | Passed |
| Strict `mypy src tests` | Passed, 133 files |
| Normal single-process pytest | **800 passed in 67.33 s; zero failed/errors/skips** |
| Actual restricted-role PostgreSQL cases | **8 passed**, included above |
| Factor integrity/provenance manifest check | **6 datasets / 9,363 factors, passed** |
| Fresh OpenAPI / generated TypeScript | Byte-identical |
| Prettier / TypeScript noEmit / production build | Passed |
| Angular unit tests | **13 passed** |
| Public desktop/mobile browser tests | **27 passed** |
| Authenticated workspace browser tests | **5 passed** |
| Isolated built-wheel imports/legacy/defaults/scenario checks | Passed |

The wheel smoke imports the core, compatibility and CLI modules from the wheel,
verifies the CLI uses the core, executes all 16 scenarios through both constructors,
loads all three genuine old pickle types and checks method identity/default data.
Full logs, JUnit and verification JSON (local artifact: `evidence/calculator/verification.json`; see [evidence policy](EVIDENCE_POLICY.md)) are
under evidence/calculator/ (local artifact: `evidence/calculator/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Completion boundary

**Step 4b complete.** Next is inventory migration (4c), then energy (4d), each
independently gated. Public compatibility shims remain until downstream migration;
no additional wrappers are needed simply to move aggregation functions.

The wider architecture, reporting-standard/transitional/taxonomy/mapping controls,
organization-wide activity-evidence lineage and immutable snapshot contracts remain
pending. No ESRS/PCAF coverage, assurance, filing-compliance or production-readiness
expansion is claimed. Hosted CI, deployment, Docker and external Arelle runs were
not performed. The genuine live demo on port 8000 was not modified or restarted.


## Subsequent inventory leaf

Inventory migration (4c) has completed separately: [INVENTORY.md](INVENTORY.md).
Its final normal session passed **1,043 tests**, including 8 real PostgreSQL cases.
The original aggregation class now has exact canonical/public/legacy aliases; no
wrapper or additional port was needed. Calculator-only results above are historical.
