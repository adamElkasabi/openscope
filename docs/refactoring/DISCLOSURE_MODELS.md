# Disclosure 8a — report models and metrics

Baseline: `3994df3a5ef4d40f59f70448b071eff08fb54972` (completed PCAF 7d).

## Ownership and scope

- `reporting/domain/models.py` owns the existing mutable `Framework`, `Row`,
  `Period` and `Disclosure` values, comparative properties, readiness projection
  from supplied checks, and established `as_dict` projection.
- `reporting/domain/metrics.py` owns inventory-to-disclosure scope, biogenic,
  energy and revenue-intensity metrics and missing-category lookup semantics.
  Aggregation calls, arithmetic order and unknown-energy propagation are unchanged.
- `disclosure.py` re-exports the identical classes and aliases `_metrics`/`_value`
  to their canonical functions. Existing imports and genuine historical pickles
  resolve to those same types; new pickles use canonical module paths.
- API/CLI/XBRL consumers import canonical report types. They still call the
  existing build/render workflow. No framework, SQL, HTTP, file or export adapter
  is imported by the reporting domain; subprocess cold-import tests enforce this.

This is **8a only**. Readiness checks and basis policy, input validation and its
order, framework table assembly, labels/references/row ordering and renderers
remain in `disclosure.py` unchanged. That module is deliberately not claimed to
be finished or an alias-only shim yet. Step 8b will own readiness; catalog/profile
mapping and export/validation/bundling remain independently gated 8c/8d work.
XBRL implementation is unchanged except its model import. No taxonomy, filing
compliance or methodology coverage is added; existing partial-export limits and
`filing_compliant=false` semantics still apply.

## Frozen references and preservation

Before source edits, Python 3.11, 3.12 and 3.13 each captured:

- 236 complete ESRS/ISSB reports using the existing 118-case energy input corpus,
  including distinct current/prior/base inventories, revenue/currency/ETS inputs,
  calculation errors and optional grid mixes; exact metrics, full report objects
  and JSON/CSV/Markdown strings are frozen, not just selected totals.
- 13 rejected inputs with exact exception text and validation precedence.
- Eight comparative-row cases covering absent/zero/negative denominators and
  small fractional values; four genuine pre-move class/enum pickles.
- Constructor/build signatures, dataclass field order and renderer section titles.

Interpreter-specific fixtures are intentional: preserve the baseline arithmetic,
not a cross-interpreter approximation. They are test dependencies under
`tests/integration/contracts/fixtures/disclosure/`, not verification-run dumps,
and were not regenerated after extraction. Earlier references and tests are
unchanged. Additional tests cover mutation, independent default factories, live
readiness after check mutation, exact alias identity, missing-vs-zero category
semantics, canonical consumers and architectural guard rejection examples.

An independent executable-AST comparison confirms all 18 moved or retained
classes/functions in the original disclosure module are identical after ignoring
added docstrings and the two function renames. The entire XBRL AST is identical
except its canonical type import. All 389 other pre-existing files outside the
explicit source/wiring/CI/documentation allowlist remain byte-identical.

## Verification

Full local backend gates passed on all three interpreters:

| Python | Full suite | Real PostgreSQL cases | Duration |
|---|---:|---:|---:|
| 3.11.18 | 2,614 passed | 11 | 151.78 s |
| 3.12.16 | 2,614 passed | 11 | 152.45 s |
| 3.13.18 | 2,614 passed | 11 | 152.40 s |

All runs have zero failures/errors/skips. Python 3.13 pytest reports 83 warnings;
SQLite unclosed-connection ResourceWarnings remain unsuppressed (including one
additional stderr emission outside the summary). This is not a warning-free claim.
Ruff, formatting, strict mypy (229 files), migrated-domain style gates,
and fresh-wheel disclosure contracts passed on all three versions. The factor
manifest check passed for six datasets and 9,363 factors. OpenAPI and generated
TypeScript contracts are byte-identical. Frontend formatting/type checking and
production build passed, as did 13 frontend unit tests, 27 public browser cases
and five workspace browser cases.

Reproduce the backend and new contract gates with:

```sh
ruff check .
ruff format --check .
ruff check src/openscope/reporting --select D,ANN --config 'lint.pydocstyle.convention="google"'
mypy src tests
pytest tests/integration/contracts/test_disclosure_model_contracts.py tests/integration/architecture/test_reporting_boundaries.py
pytest --cov=openscope --cov-report=term-missing
python scripts/audit_factors.py --check
```

Run the full suite on Python 3.11/3.12/3.13, providing the existing
`OPENSCOPE_TEST_POSTGRES_OWNER` test database configuration to execute the real
PostgreSQL cases. CI's migrated-domain docstring/annotation gate includes the new
reporting package. API generated-contract byte comparisons, complete frontend and
both browser projects, and a freshly built wheel on all three interpreters are
separate acceptance gates, not implied by focused pytest success.

Raw logs/JUnit/dependency/preservation output remains ignored locally or in a
separate evidence archive. No hosted CI, remote push, deployment, Docker build or
live Arelle execution is implied by local results. Temporary compatibility paths
still require actual deletion at Step 13. Remaining flat-test layout closure is
mandatory at Step 15; no old assertions were dropped or weakened here.
