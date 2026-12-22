# Factor registry and adapter separation — COMPLETE (ADR-001 step 3)

Baseline: `52d483a` (model-ownership milestone). No factor values, accounting methods,
reporting applicability or dataset assets are changed by this structural milestone.

## What exists, and why

| Surface | Responsibility |
|---|---|
| `factors/domain/registry.py` | Direct in-memory add/merge/get/resolve/search, ordering and membership |
| `factors/domain/edition.py` | Year-shaped identifiers and direct edition-selection functions |
| `infrastructure/files/factors.py` | CSV parse/write, encoding/precision/columns and file lifecycle |
| `infrastructure/datasets/factors.py` | Explicit bundled catalog and resource loading |
| `accounting/domain/ports.py::FactorReader` | Calculator-owned read contract: `get`, `resolve`, membership |
| Existing `factors/registry.py` | Temporary loading-capable compatibility subclass, not another engine |

### Anti-ceremony decision

**One Protocol, three operations, one current consumer.** The calculator now accepts
that read contract; a fake with no iteration, search, mutation, database or CSV APIs
runs actual emissions arithmetic and upstream derivation. The default legacy
`Calculator()` still uses its historical bundled-registry convenience; moving that
composition out of the legacy engine belongs to the later accounting migration.
No files are loaded when a reader (including an empty registry) is injected.

There is **no unused FactorLoader interface**, generic repository, unit of work,
use-case object, service wrapper or extra calculation DTO. File adapters are direct
functions. Registry mutation/search remain direct methods. Edition selection remains
a direct function. Nothing was added to `shared`. Public compatibility wrappers are
transitional and retain convenience APIs; they do not duplicate lookup or arithmetic.
The ADR now makes these admission rules explicit: reuse alone does not justify a
shared module or port, and migration checkpoints do not require runtime layers.

This refines the earlier row-3 loader-Protocol suggestion in response to the user's
anti-over-layering instruction. A loader port can be introduced later only when a
named consumer requires interchangeable external behavior; current callers need only
explicit local functions. The real calculator read seam belongs to accounting, not
the factor provider or `shared`.

## Caller and compatibility changes

- Service and CLI compose the pure registry through explicit adapters; CLI export
  paths and the existing factor audit script call the CSV functions directly.
- Calculator annotations consume `FactorReader`; all calculation, unit conversion,
  trace and Category 3 method bodies remain AST-identical. Its convenience default
  and public zero-argument behavior are retained, not declared a pure domain boundary.
- Public `openscope.FactorRegistry`, `openscope.factors.FactorRegistry` and historical
  `openscope.factors.registry.FactorRegistry` remain the same loading-capable class.
  It inherits canonical policy and retains from_csv/bundled/dataset/catalog/to_csv,
  exact lookup, merging, search and iteration. Legacy merge results remain loading-
  capable. CSV factories retain requested subclass construction and builder hooks.
- The canonical pure registry is a distinct base type and deliberately has **no**
  filesystem/catalog methods. Legacy instances satisfy that type and the reader
  contract. Genuine pre-migration registry pickles load correctly.
- CSV parsing helper bodies, gas order, numeric precision, columns, source labels,
  error locations, comment handling and duplicate-before-later-row error order are
  preserved. Files close on parsing and duplicate errors. Existing row numbers are
  CSV records after comment filtering, not original physical line numbers.
- Bundled assets remain at the same `openscope.factors.data` package path. No resource
  move, schema/data migration, external download or licensing change was introduced.

## Preservation evidence

Before implementation, captured every dataset's factor count, ordered serialized-
model fingerprint, exported CSV fingerprint, available catalog, selection notes and
an actual legacy registry pickle. New integration tests reproduce all six exact
bundled datasets plus the combined `desnz` load (8,022 factors). The existing reviewed
factor inventory still passes: **6 datasets / 9,363 factors**; this is an integrity/
provenance inventory, not independent verification of every source publication.

A separate deterministic diagnostic compares the trusted committed old registry
against the pure one: **200 generated trials / 1,733 resolve cases**, including
fallback notes, exact/missing IDs, search, mutation, merge and duplicate failures.
The old implementation is not copied into the application or normal test suite.

Preservation manifest (local artifact: `evidence/factors/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)): eight unchanged pure
registry method ASTs, five unchanged CSV helper ASTs, every non-constructor calculator
method unchanged. **298 existing test function bodies/decorators** are retained,
except explicit model-versus-policy guard dispatch. Its old model predicate is
unchanged; new policy/port and module-inventory guards cover every newly added domain
surface. **72 frontend/reference/dataset/earlier-contract files** are byte-identical.
No old reference fixture or reviewed factor manifest was rewritten.

## Gates

| Gate | Result |
|---|---|
| Ruff / format / migrated Google docs and annotations | Passed |
| Strict `mypy src tests` | Passed, 125 files |
| Normal single-process pytest | **624 passed in 73.96 s, zero failures/errors/skips** |
| Actual PostgreSQL restricted-role cases | **8 passed**, included above |
| Existing factor integrity/provenance audit | **6 datasets, 9,363 factors; passed** |
| Fresh OpenAPI / generated TypeScript | Byte-identical |
| Prettier / TypeScript noEmit / production build | Passed |
| Angular units | **13 passed** |
| Public desktop/mobile browser tests | **27 passed** |
| Authenticated workspace browser tests | **5 passed** |
| Built-wheel isolated import/data/export/legacy/calculation smoke | Passed |

The wheel smoke imports all new surfaces from the wheel, verifies every dataset's
model and CSV fingerprints, checks all six raw packaged CSV bytes, exercises the
legacy pickle/API, and calculates **53.1171 kg CO2e** for the existing natural-gas
smoke case. Logs/JUnit/verification are under evidence/factors/ (local artifact: `evidence/factors/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Completion boundary

**Factor-registry milestone complete.** Next approved work is bounded accounting
migration (quality first), not a collection of repository/use-case wrappers.
The wider architecture and reporting-version/activity-evidence-lineage features are
still pending. Shared remains the existing small kernel; factor policy stays in
factors. No new ESRS/PCAF coverage, assurance, filing compliance, production readiness,
real scanner/mail capability, hosted CI, deployment or external Arelle run is claimed.
The genuine demo on port 8000 was neither modified nor restarted.


## Subsequent accounting leaf

The next bounded quality-policy leaf (4a) has since completed separately:
[QUALITY.md](QUALITY.md), with **743 passing tests** in a normal session including
8 real PostgreSQL cases. The factor-stage results above remain historical evidence
for that earlier commit; calculator/inventory/energy migration is still pending.
