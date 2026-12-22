# Accounting quality policy — COMPLETE (ADR-001 step 4a)

Baseline: `7debcc6` (factor-registry milestone). This completes the first bounded
accounting leaf, **not** the full calculator/inventory/energy migration.

## Changes

- Canonical policy: `openscope.accounting.domain.quality`.
- Two direct functions remain: `score` and `weighted_score`. No policy class, port,
  repository, use-case wrapper, new DTO or `shared` module was introduced.
- The legacy engine and inventory now import accounting-owned policy directly.
- `openscope.quality` retains exact identity-preserving function aliases for explicit
  legacy imports and historical function pickle globals. New pickles use canonical
  locations. The intentional root library export list is unchanged.
- Added public Google-style Args/Returns documentation and explicit exports. The
  module clarifies that this is the existing **generic inventory quality indicator**,
  not asset-specific PCAF scoring, regulatory completeness or independent assurance.
- Added a narrow source-boundary guard and extended the existing explicit module
  inventory to cover it. The quality policy has no frameworks, loaders, filesystem,
  application-service or root-facade dependency. Existing parent initializers remain
  legacy composition; this does not claim the whole package is lightweight yet.

## Exact preserved policy

The method bases remain supplier-specific 1, hybrid 2, average-data 3, spend-based 4,
estimated 5. Add one for illustrative factors and one when the factor is **more than
five years** older than the explicit reporting year; cap at five. Missing years do
not cause inferred penalties, and activity dates do not replace the reporting year.

Weighting still consumes the supplied results once, uses CO2e rather than a line
average, rounds to two decimals, and returns None for empty or nonpositive totals.
Existing signed-weighting behavior is unchanged, not redesigned as a removals
methodology. The caller selects the reporting boundary: Inventory continues to pass
headline results, avoiding duplicate location-/market-based Scope 2 weighting.

## Tests and preservation

New mirrored tests cover all **90 method/status/year combinations**, five-/six-year
age thresholds, missing dates, cap behavior, zero/nonpositive totals, rounding,
relative weights, one-pass generators and non-mutation. Integration checks cover
legacy identity and headline Scope 2 weighting.

A fixture captured **before implementation** records the scoring matrix plus both
complete demo inventories (the UK case uses bundled factors plus DESNZ 2025, as in
the actual workflow). Every serialized calculation result, provenance/trace and
inventory summary matches its pre-migration fingerprint. This is a compatibility
reference, not independent certification of the scoring method.

Preservation manifest (local artifact: `evidence/quality/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)):

- Entire quality policy AST, including the base map, is identical after excluding
  documentation, imports and explicit exports.
- Engine/inventory ASTs are identical excluding imports/documentation.
- All **319 pre-existing test function bodies/decorators** are retained; the only
  test-body change is adding `quality.py` to the explicit guarded-module inventory.
  A dedicated quality guard covers that new surface.
- **91 frontend/example/reference/factor/shared/prior-contract files** remain
  byte-identical. No earlier compatibility or accounting reference fixture changed.
- **400 deterministic extra weighting comparisons** match the committed baseline.
  The old implementation is used only by an external diagnostic, not duplicated
  in production or the regular test suite.

## Verification

| Gate | Result |
|---|---|
| Ruff check / format / migrated Google docs and annotations | Passed |
| Strict `mypy src tests` | Passed, 129 files |
| Normal single-process pytest | **743 passed in 66.24 s; zero failed/errors/skips** |
| Actual restricted-role PostgreSQL cases | **8 passed**, included above |
| Existing factor manifest check | **6 datasets / 9,363 factors, passed** |
| Fresh OpenAPI / generated TypeScript | Byte-identical |
| Prettier / TypeScript noEmit / production build | Passed |
| Angular unit tests | **13 passed** |
| Public desktop/mobile browser tests | **27 passed** |
| Authenticated workspace browser tests | **5 passed** |
| Built-wheel isolated import/compatibility/result checks | Passed |

The wheel smoke imports the canonical policy, compatibility module, engine and
inventory **from the wheel**, checks all 90 historical scores, verifies historical
function globals, and reproduces both complete inventory/result/trace fingerprints.
Full logs, JUnit and verification JSON (local artifact: `evidence/quality/verification.json`; see [evidence policy](EVIDENCE_POLICY.md)) are
tracked under evidence/quality/ (local artifact: `evidence/quality/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Completion boundary

**Step 4a complete.** Next is the bounded calculator migration (4b), reusing the
existing three-operation FactorReader rather than introducing extra wrappers.
Inventory and energy follow as separately gated leaves. Default loader composition
still lives in the legacy calculator until that step; no pure-engine claim is made.

This does not implement the wider architecture, reporting-version controls,
activity-level evidence lineage, new ESRS/PCAF methods or immutable calculation
snapshots. Filing-compliance/assurance/alpha/operator caveats remain unchanged.
No hosted CI, deployment, Docker or external Arelle run is claimed. The live demo on
port 8000 was neither modified nor restarted.


## Subsequent calculator leaf

The next calculator step (4b) has completed separately: [CALCULATOR.md](CALCULATOR.md).
Its final normal session passed **800 tests**, including 8 real PostgreSQL cases.
The canonical calculator now requires a reader; only the compatibility constructor
supplies default data. Earlier quality-only results above remain historical.
