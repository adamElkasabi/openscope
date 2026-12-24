# Disclosure 8c — pinned XBRL profile and mapping catalog

Baseline: `70898de3a2c97bb920be77c23059e6447a67cfe7` (completed 8b).

## Canonical ownership

`reporting/domain/xbrl_catalog.py` owns the existing frozen `Mapping` value, pinned
profile/package/UTR metadata, supported currency allowlist, ordered row mappings,
explicit unmapped reasons, limitations, exact taxonomy selection and catalog
projection. This is one cohesive curated in-memory catalog, not a runtime taxonomy
loader, new generic registry or fabricated port/application layer.

The old root `xbrl_catalog.py` is temporary aliases only: all 20 owned legacy
exports refer to the same objects/functions as the canonical module. Historical
`Mapping` pickles resolve to the canonical frozen class; new pickles use its new
module path. Mutable dictionaries/lists retain shared identity; catalog calls
still create fresh profile/mapping projections while returning the same limitations
list reference, exactly as before.

The exporter, API extension router and explicit external-verification script now
import the canonical catalog. The script also uses already-canonical report model
imports. Their executable code is otherwise unchanged. Existing tests intentionally
continue exercising legacy imports until the separately gated consumer migration
and **actual root shim deletion at Step 13**.

## Policy is unchanged

- Exactly one selected profile: `esrs-set1-2024`; the revised 2026 draft remains
  explicitly unsupported. No automatic profile choice or taxonomy download.
- Mapping version `inventory-e1-v2`, namespace/entry point, package URL/hash,
  UTR URL/hash, all 35 mappings and their insertion order remain unchanged.
- Units/scales/decimals, 15 Scope 3 category members/dimensions, baseline axis/member,
  biogenic CO2-only notes, 25 supported intensity currencies, unmapped reasons and
  limitations are preserved exactly.
- Coverage still counts application rows, not ESRS disclosure completeness.
  Partial-export boundaries and `filing_compliant=false` remain intact.

This is **8c only**. Export, supported-subset validation and bundle use cases/adapters
remain later **8d** work. Readiness, basis, models, metric arithmetic and disclosure
rendering from 8a/8b are unchanged. No methodology/taxonomy/filing coverage expansion.

## Frozen pre-edit references

Each supported interpreter captured before edits:

- Exact catalog JSON formatting/order, constant values, constructor signature,
  field order and mapping order; 35 genuine legacy mapping pickles.
- 66 downstream cases: all 25 currencies, every one of the 35 mappings separately,
  and missing/zero/unmapped/currency/framework boundary cases. They freeze tagging
  reports, validation results/errors, exact generated XML, supported-subset instance
  results, bundle member order and every extracted bundle payload string.
- Nine unsupported taxonomy identifiers across five entry points: 45 exact
  fail-closed exceptions, including case/whitespace variants and schema URLs.
- `/api/xbrl/taxonomies` status, content type and exact response text.

ZIP timestamps are deliberately not asserted; actual bundle contents and member
order are exact contracts. No earlier fixture/reference was regenerated. Additional
independent tests cover projection freshness, shared object identity, frozen/default
mapping semantics, biogenic/category boundaries, and explicit non-compliance limits.

Executable-AST comparison establishes that the entire catalog is unchanged except
three added docstrings. The exporter, API extension router and verification script
are AST-identical after normalizing only imports. **408 other existing files** are
byte-identical outside the explicit catalog/wiring/boundary-test/ADR/checklist
allowlist. Architecture guards require a standard-library-only canonical catalog,
an alias-only legacy module, canonical production/script consumers and cold imports
that do not load legacy catalog/export orchestration or framework/ORM adapters.

## Completed local gates

| Python | Full suite | Real PostgreSQL cases | Duration |
|---|---:|---:|---:|
| 3.11.18 | 3,056 passed | 11 | 176.25 s |
| 3.12.16 | 3,056 passed | 11 | 186.63 s |
| 3.13.18 | 3,056 passed | 11 | 176.80 s |

All runs have zero failures/errors/skips. Python 3.13 pytest reports 83 warnings;
SQLite ResourceWarnings remain unsuppressed, including an additional stderr
emission outside the summary. This is not a warning-free claim.

Ruff/formatting, migrated-domain docstring/annotation checks and strict mypy
(236 files) pass. Fresh-wheel contracts, including prior 8a/8b report/pickle/basis
references, pass on all three interpreters. The factor manifest passes for six
datasets/9,363 factors. OpenAPI and generated TypeScript remain byte-identical.
Frontend formatting/types/production build pass, together with 13 unit tests,
27 public browser cases and five workspace browser cases. This gate adds 158 tests.

## Reproduce verification

```sh
ruff check .
ruff format --check .
ruff check src/openscope/reporting --select D,ANN --config 'lint.pydocstyle.convention="google"'
mypy src tests
pytest tests/integration/contracts/test_xbrl_catalog_contracts.py tests/unit/reporting/test_xbrl_catalog.py tests/integration/architecture/test_reporting_boundaries.py
pytest --cov=openscope --cov-report=term-missing
python scripts/audit_factors.py --check
```

Run the complete suite on Python 3.11/3.12/3.13 with the existing
`OPENSCOPE_TEST_POSTGRES_OWNER` test database configuration for real PostgreSQL
coverage. Fresh-wheel, generated API byte comparison, frontend/type/build and both
browser projects are separate acceptance checks. The migrated-domain CI style gate
already includes the reporting package.

Raw logs/JUnit/preservation dumps stay ignored or separately archived. Tracked
frozen test inputs/expected results are intentional test dependencies, not run dumps.
No hosted CI, remote push, deployment, Docker build, runtime taxonomy download or
external Arelle execution is implied. Step 13 shim deletion, Step 15 remaining-flat-
test closure and other pending large-module migrations remain mandatory.
