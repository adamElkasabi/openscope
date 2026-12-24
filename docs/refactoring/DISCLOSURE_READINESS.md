# Disclosure 8b — readiness and basis-of-preparation policies

Baseline: `889af3ff71b2925bdaf50dfeec6a4767db11a9f1` (completed 8a).

## Ownership

- `reporting/domain/readiness.py` owns the existing readiness checks, factor-edition
  comparison, Category 3 diagnostics and period-labelled energy checks.
- `reporting/domain/basis.py` owns the existing basis-of-preparation text from
  inventory source/method/GWP/quality metadata and framework/grid options.
- `disclosure.py` aliases its historical helper names to canonical functions.
  The report builder still invokes them at the same points, with the same arguments.
  No readiness or basis implementation remains duplicated in the root module.

These are directly callable pure policies, not an artificial application/port
layer. Neither module imports legacy disclosure, XBRL, API/CLI, framework/ORM,
file I/O or rendering code. The canonical report models and metric implementation
from 8a remain byte-identical. `Disclosure.ready` continues to project the supplied
checks; no second readiness definition or filing-compliance guarantee is introduced.

**Ordering is intentionally unchanged:** current-period checks are stably sorted
by blocker/warning/info severity. The builder then appends prior-period energy
checks, followed by base-period energy checks, for ESRS only. It does not globally
re-sort those comparative diagnostics. Identical year/undated labels, messages,
severity, presence/absence decisions and basis paragraph ordering are preserved.

## Pre-edit references and independent evidence

Before source edits, all three interpreters captured **272 cases each**, covering
both ESRS/ISSB, the existing 118-case energy corpus and 18 targeted policy cases.
Each freezes individual readiness/energy/Category 3 checks, source editions and
edition differences, basis paragraphs, full reports and exact JSON/CSV/Markdown.
All **20 existing check codes** are exercised, checked against the implementation.

Targeted cases include illustrative factors and zero emissions, spend-based shares
at/above 50%, zero/negative totals, all 15 Scope 3 categories, manual/derived Category
3 and multiple sources, factor-family/year matching, non-energy/unknown metadata,
undated/zero years, alternate GWP sets, source-order ties, and the basis source-share
rounding threshold. Existing 8a fixtures, genuine old pickles and all other earlier
references are unchanged, not regenerated to match the extraction.

Additional independent tests assert empty-report severity order, fresh returned
lists, live metadata reads without caching, current/prior/base input semantics,
and comparative warning append order. Architecture tests enforce cold imports,
reject outward/relative/file/framework dependencies, and assert that legacy
`disclosure.py` owns only build/format/render functions, not readiness policies.

An independent executable-AST check confirms all **12 moved/retained functions**
from the 8a disclosure module are unchanged after ignoring added docstrings and
normalizing the three canonical function names and internal energy-check reference.
The year regex and renderer section titles are exact AST matches. **403 other
existing files** are byte-identical outside the explicit disclosure/boundary-test/
ADR/checklist allowlist, including all XBRL, API/CLI, 8a model/metric and earlier
reference/test code. The expanded prior architecture guard adds allowed owned
surfaces and canonical models dependencies without relaxing its outward-I/O ban.

## Completed local gates

| Python | Full suite | Real PostgreSQL cases | Duration |
|---|---:|---:|---:|
| 3.11.18 | 2,898 passed | 11 | 147.79 s |
| 3.12.16 | 2,898 passed | 11 | 147.67 s |
| 3.13.18 | 2,898 passed | 11 | 148.19 s |

All runs have zero failures/errors/skips. Python 3.13 pytest reports 83 warnings;
SQLite ResourceWarnings remain unsuppressed, including an additional stderr
emission outside that summary. This is not a warning-free claim.

Ruff/formatting, migrated-domain docstring/annotation checks and strict mypy
(233 files) pass; freshly built wheel contracts pass on all three interpreters.
The factor manifest check passes for six datasets/9,363 factors. OpenAPI and
generated TypeScript contracts remain byte-identical. Frontend formatting/type
checking and production build pass, together with 13 unit tests, 27 public browser
cases and five workspace browser cases. This gate adds 284 tests.

## Verification commands

```sh
ruff check .
ruff format --check .
ruff check src/openscope/reporting --select D,ANN --config 'lint.pydocstyle.convention="google"'
mypy src tests
pytest tests/integration/contracts/test_disclosure_readiness_contracts.py tests/unit/reporting tests/integration/architecture/test_reporting_boundaries.py
pytest --cov=openscope --cov-report=term-missing
python scripts/audit_factors.py --check
```

Run the complete suite on Python 3.11/3.12/3.13; provide the existing
`OPENSCOPE_TEST_POSTGRES_OWNER` connection to execute the real PostgreSQL cases.
The CI migrated-domain style gate already includes `reporting`. Generated API
contract byte comparison, complete frontend/type/build/browser gates and fresh-wheel
contracts on all supported interpreters are separate acceptance checks.

Raw logs/JUnit/dependency/preservation reports remain ignored or separately
archived. Frozen inputs/expected results under `tests/integration/contracts/fixtures/`
are intentional tracked test dependencies, not run-output dumps.

## Deliberate remaining scope

This completes **8b only**. Table construction/input validation and rendering are
still in the root disclosure module; it is not claimed to be a final facade.
Catalog/profile mapping is next, separately gated **8c**. Export/validation/bundle
use cases and adapters are later **8d**. All XBRL implementation/catalog/assets and
filing-compliance limitations remain unchanged. No methodology expansion, remote
push, hosted CI, Docker, deployment or external Arelle execution is implied.
Temporary shims still require actual deletion at Step 13; remaining flat tests
must be resolved by Step 15. Other pending large modules remain open.
