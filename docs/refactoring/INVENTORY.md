# Accounting inventory — COMPLETE (ADR-001 step 4c)

Baseline: `add9d9b` (calculator leaf). This is a bounded ownership migration of
existing aggregation, **not a new accounting methodology or reporting schema**.

## Design and compatibility

- `accounting/domain/inventory.py` owns the existing single Inventory class. It
  takes explicit `EmissionResult` values, materializes the iterable once, and
  retains the original result references and mutability.
- **No new ports, repositories, use-case wrappers, DTOs, shared modules or
  compatibility subclasses.** Inventory already has a pure arithmetic boundary;
  no dependency injection mechanism was needed.
- All production consumers (API, supplier incorporation, CLI, disclosure, energy,
  pathways, targets and the root public export) now import the canonical class.
  These callers change imports only; their executable bodies are preserved.
- `openscope.inventory.Inventory` and `openscope.Inventory` are exact aliases of
  the canonical class. Constructor/method signatures, defaults and annotations
  match the original. The legacy module has an explicit `__all__` export.
- Genuine old `openscope.inventory.Inventory` pickle bytes still deserialize.
  Newly serialized inventories record `openscope.accounting.domain.inventory`;
  forward readability by older package versions is not promised.
- Every public method/class/constructor has Google-style documentation. Strict
  annotations are preserved; the existing summary dictionary schema is unchanged.

## Accounting behavior retained

Scope 2 location- and market-based totals remain separate. `scope2_t()` defaults
to location-based; `total_t()` defaults to market-based plus the existing
location-only-site fallback. Site fallback does not invent a partial-market
allocation; a paired site's unknown/unequal energy is flagged as a coverage gap.
Energy equality alone is not evidence that meters or contractual periods match.
Explicit energy precedes quantity/unit conversion in coverage comparisons.

Headline quality weighting, illustrative share and hotspots use the same existing
headline result selection, not both Scope 2 methods. Stable ordering, category
sorting, omitted unassigned categories, rounding, missing-site labels, signed
results and Python slice limits are unchanged. An unassigned Scope 3 category
still contributes to Scope 3 total. These preserved behaviors are not new
completeness, assurance, PCAF-quality or disclosure-readiness guarantees.

## Preservation evidence and tests

Before edits, captured **218 complete original inventories**:

- **18 selected cases**: empty/all scopes, LB-only/MB-only/mixed sites, missing-site
  fallback/pair, energy mismatch/unknown units/explicit energy/unit conversion/
  tolerance, missing Scope 2 method, unassigned Scope 3, zero/signed cancellation,
  stable hotspot ties and rounding.
- **200 deterministically seeded cases** mixing scopes/methods/sites/categories,
  energy quantities, unconvertible units, explicit energy, scores and factor status.

Every case checks totals, fallback sites, coverage gaps, market-data presence,
category totals, both headline methods, ordered headline/hotspot selections at six
slice limits, quality, illustrative share and every summary field. These are
compatibility snapshots, **not independent correctness references**. Separate
hand-calculated unit tests verify scope/headline arithmetic and quality weights,
partial-market behavior, category omission, conversion/explicit-energy precedence,
empty/cancelled totals, stable ordering, result identity and mutability. A runtime
I/O trap verifies direct aggregation needs no files/resources. Existing independent
accounting, energy, Category 3 and disclosure reference tests remain passing.

Preservation manifest (local artifact: `evidence/inventory/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)) proves:

- The **entire original module AST** is identical after excluding imports,
  documentation and the added export list: all **17 method bodies/signatures**.
- All **eight production caller/facade files** have import-only changes.
- **341 pre-existing test functions** retain their bodies/decorators; the sole
  deliberate exception adds inventory.py to the explicit domain guard inventory.
- **106 protected files** remain byte-identical: frontend/examples/references,
  factor/shared modules, earlier accounting modules, engine compatibility facade,
  factor manifest and prior contract fixtures.
- All 218 fixture expectations and genuine old pickle bytes equal the original
  before-migration capture.

A mirrored inventory source guard rejects adapters/frameworks, files, concrete
registries, legacy facades and outward energy imports. Its negative examples run
in the normal test session; a consumer guard rejects legacy Inventory imports in
production. This is a module boundary check, not whole-root-package isolation.

## Final verification

| Gate | Result |
|---|---|
| Ruff / format / migrated Google docs and annotations | Passed |
| Strict `mypy src tests` | Passed, **137 files** |
| Normal single-process pytest | **1,043 passed in 82.86 s; zero failed/errors/skips** |
| Actual restricted-role PostgreSQL cases | **8 passed**, included above |
| Factor integrity/provenance manifest | **6 datasets / 9,363 factors, passed** |
| Fresh OpenAPI / generated TypeScript | **Byte-identical** |
| Prettier / TypeScript noEmit / production build | Passed |
| Angular unit tests | **13 passed** |
| Public desktop/mobile Playwright | **27 passed** |
| Authenticated workspace Playwright | **5 passed** |
| Built-wheel imports and complete scenario replay | Passed |

The isolated wheel smoke verifies nine modules load from the built wheel,
canonical identity in every inventory consumer, all 218 snapshots, retained result
identity and genuine legacy/new pickle round trips. Raw logs/JUnit, preservation
hashes and verification JSON (local artifact: `evidence/inventory/verification.json`; see [evidence policy](EVIDENCE_POLICY.md)) are in
evidence/inventory/ (local artifact: `evidence/inventory/`; see [evidence policy](EVIDENCE_POLICY.md)). The delivery evidence archive also
contains the capture, preservation, full-gate and wheel scripts.

## Completion and next boundary

**Step 4c complete. Next: energy policy (4d)**, independently reviewed and gated;
no energy arithmetic moved here. Public compatibility aliases remain intentionally
until downstream migration/removal is authorized.

The broader architecture, reporting-standard/transitional/taxonomy/mapping
controls, immutable evidence-lineage snapshots and standards-coverage expansion
remain pending. Existing supplier database snapshots are not an organization-wide
immutable evidence model. PCAF remains 7 of 10 asset classes; supported XBRL stays
2024 Set 1, 35 mappings / 20 numeric concepts, formulas disabled and
`filing_compliant=false`. No revised-ESRS-taxonomy or filing-compliance claim.

Commit is local/unpushed; hosted CI, deployment, Docker and external Arelle runs
were not performed. The genuine demo on port 8000 was not modified or restarted.


## Subsequent larger increment

Accounting energy 4d and classification models/pure rules 5a have now completed as
separate fully gated checkpoints: [ENERGY.md](ENERGY.md) and
[CLASSIFICATION.md](CLASSIFICATION.md). Inventory-only results above are historical.
