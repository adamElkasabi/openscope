# CI repair: frozen inventory snapshots across Python versions

## Scope and cause

Baseline: `c9259101ad1073d8fa06e55e7c41af79473ef307` (classification 5a–5d complete).
This is a test-harness repair, not another structural migration or an accounting change.

The reported Python 3.11 failure was reproduced with the full CI coverage command:
**79 failed, 1,400 passed, 8 skipped**. All 79 failures were in
`test_complete_original_inventory_output`; the eight skips were the PostgreSQL tests
without a configured server. No other test failed. In particular, the energy
snapshots and existing JSON/CSV/Markdown disclosure hashes passed unchanged.

A read-only comparison of all 218 inventory cases found 177 differing float leaves
in those 79 cases, no type/structure/order/non-float differences, and a maximum
absolute difference of `3.552713678800501e-15`. The largest difference was three
representable float steps in `illustrative_share`.

Python 3.12 changed the built-in float summation algorithm. The same unchanged
inventory source and frozen inputs produce these results:

| Interpreter | `seeded-1` Scope 1 tonnes | Frozen value |
|---|---:|---:|
| 3.11.18 | 3.200748323923059 | 3.2007483239230585 |
| 3.12.16 | 3.2007483239230585 | 3.2007483239230585 |
| 3.13.18 | 3.2007483239230585 | 3.2007483239230585 |

For the same input, `math.fsum` gives the frozen value on all three interpreters.
A separate `[1e16, 1.0, 1.0, -1e16]` probe gives `sum == 0.0` on 3.11 and
`sum == 2.0` on 3.12/3.13, while `fsum == 2.0` throughout. These are read-only
diagnostics; neither `sum` nor any production calculation was replaced or patched.
The 3.12/3.13 diagnostic comparisons have **zero** differences from the frozen cases.

## Bounded repair

`tests/support_assertions.py::assert_snapshot_equal` compares JSON-shaped snapshots
with exact types, dictionary keys and key order, list lengths and order, and exact
leaf values unless a float path is explicitly selected. It rejects non-finite
floats and retains exact zero, including its sign. There is no absolute tolerance
floor and no broad `pytest.approx` default.

Only these eight top-level inventory paths permit up to **four representable
float steps** (one step beyond the measured maximum of three):

- `scope1_t`
- `scope2_default_t`
- `scope2_location_t`
- `scope2_market_t`
- `scope3_t`
- `total_default_t`
- `total_location_t`
- `illustrative_share`

This very small interpreter-rounding allowance is not an accounting materiality
threshold. Every other numeric field stays exact, including category totals and
quality values. IDs, strings, flags, ordering, rendered summaries, legacy class
identity, and the same-interpreter pickle round-trip equality stay exact too.
The helper is used only for the two frozen inventory comparisons. The energy
contract test and disclosure hashes were not edited.

There are **41 new regression cases**. They exercise positive and negative values,
power-of-two boundaries, tiny/large magnitudes, four-step acceptance and five-step
rejection in both directions, the actual reported 3.11 values, explicit nested
paths, and rejection of type changes (including bool/int/float confusion), changed
keys/order/lengths/IDs/flags, unselected float differences, zero drift, non-finite
values, and materially changed numbers. The reference is not mutated.

## Verification

All runs below used the full collected suite, not a file-by-file substitute.
The configured local PostgreSQL 17 server ran the eight isolation tests on every
interpreter; there were **zero skips, failures or errors** after the repair.

| Gate | Result |
|---|---|
| Python 3.11.18, full pytest with coverage | 1,528 passed; 109.15 s; 95% coverage |
| Python 3.12.16, full pytest with coverage | 1,528 passed; 116.70 s; 95% coverage |
| Python 3.13.18, full pytest with coverage | 1,528 passed; 111.77 s; 95% coverage |
| Ruff lint and format | Passed on each interpreter |
| Strict mypy | 171 source files, passed on each interpreter |
| Migrated-code Google docstrings and annotations | Passed |
| Factor manifest audit | Passed: 6 datasets, 9,363 factors |
| OpenAPI and generated TypeScript | Byte-identical to checked-in contracts |
| Frontend Prettier and TypeScript | Passed |
| Angular unit tests | 13 passed |
| Angular production build | Passed |
| Public Playwright flows/accessibility/mobile | 27 passed |
| Authenticated workspace/supplier Playwright | 5 passed |
| Fresh wheel and isolated classification/pipeline smoke | Passed |
| Existing demo | HTTP 200; not modified or restarted |

The 3.13 coverage run also emitted **83 SQLite ResourceWarnings** about unclosed
connections during test-resource garbage collection. They are retained in the raw
log; no warning filters, suppressions, or production lifecycle changes were added.
This repair does not claim to resolve that separate resource-lifecycle concern.

### Preservation

- Production `src/`, all original contract fixture bytes, workflow configuration,
  public API contracts, and frontend sources are unchanged from the baseline.
- No snapshots were regenerated, no expected accounting numbers were rounded or
  rewritten, and no existing tests were removed or skipped.
- The only modified pre-existing files are the inventory contract test and the
  existing test-assertion helper. One new test module plus this report/evidence
  were added. No application interface, wrapper, or shared production layer was added.

### Evidence and rerun

Raw results (the two largest 3.13 files are losslessly gzip-compressed) are in `evidence/ci-portability/` (local artifact: `evidence/ci-portability/`; see [evidence policy](EVIDENCE_POLICY.md)):

- `before-py311-coverage.log` / `before-py311.xml`: entire reproduced failure set.
- `before-py312-contracts.log`: 339 inventory/energy contract tests passed before repair.
- `diagnosis-3.11.json`: all 177 exact leaf differences and summation probes.
- `diagnosis-3.12.json` / `diagnosis-3.13.json`: exact-match comparisons and probes.
- `python-3.11.log`, `python-3.12.log`, `backend.log.gz`: lint/type/coverage results.
- `pytest-3.11.xml`, `pytest-3.12.xml`, `pytest-3.13.xml.gz`: full post-repair JUnit reports.
- `frontend.log`, `wheel-build.log`, `wheel-smoke.log`: other full-gate results.
- `preservation.json` / `verification.json`: machine-readable scope and outcomes.

For each supported Python interpreter, install `.[dev]` in an isolated environment
and run the workflow's Ruff, Google-docstring/annotation, mypy and coverage commands.
For no-skip verification, point `OPENSCOPE_TEST_POSTGRES_OWNER` at a disposable
PostgreSQL 17 owner connection before running:

```sh
python -m pytest --cov=openscope --cov-report=term-missing --junitxml=pytest.xml
```

No CI matrix entry was removed, and no fail-fast or dependency behavior was changed.
The supplied workflow leaves matrix fail-fast at its default: a failed matrix job
can cancel its siblings, so a canceled 3.13 job is not itself evidence of a 3.13
test failure. The Docker job depends on both Python and web, so a failed Python job
can explain its skip. These are workflow-level explanations, not a claim to have
retrieved the hosted job logs. Hosted rerun, Docker smoke and independent Arelle
validation were not executed for this test-only patch. The previous milestone's
local gate covered 3.13 only; this repair closes that local supported-version gap.
