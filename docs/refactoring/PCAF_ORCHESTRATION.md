# PCAF 7d — calculation orchestration, template adapter and snapshot use cases

Calculation/HTTP capture baseline: `e14b00a88e158ded7a1b896975cf74e9f2685ded` (7c).
Structural extraction baseline: `8b3b6f6dbd59ae71be79618fed21f80aaacb8612`.

## Separately authorized prerequisite

A new rollback regression exposed an existing SQLite legacy-transaction defect:
a released first savepoint could persist a frozen-property reservation despite a
failed calculation/commit or session close. The user authorized a separate fix.
Commit `8b3b6f6` establishes a physical SQLite outer transaction only when needed
before reserving that baseline. PostgreSQL behavior and read-only requests are not
changed. See [PCAF_ATOMICITY.md](PCAF_ATOMICITY.md). This is an explicit correctness
change, not disguised as preservation. Three failing SQLite assertions were retained
and pass after the fix; the originally failing 7d transaction regression also passes.

## Completed ownership

- `pcaf/application/method_values.py`: original parsed-type dispatch and explicit FX.
- `pcaf/application/calculate_exposure.py`: one included exposure, ordered issues,
  financial warnings, sovereign boundaries, result line and trace assembly.
- `pcaf/application/calculate_portfolio.py`: existing perimeter, exclusions, ordered
  groups, aggregate/coverage/weighted-quality assembly and complete result contract.
- `pcaf/domain/coverage.py`: one owner for pinned methodology metadata and existing
  supported/unsupported coverage; versioned schemas re-export unchanged values.
- `infrastructure/files/pcaf_templates.py`: sole bundled-template file adapter,
  preserving the original resource bytes and fresh JSON parsing on every call.
- `pcaf/application/{snapshots,ports}.py`: calculate, save, list and read workflows
  through one demonstrated consumer-owned store contract, without HTTP/ORM imports.
- `infrastructure/persistence/pcaf_snapshots.py`: caller-owned SQLAlchemy session,
  original tenant-scoped queries, corrected reservation/savepoint algorithm and
  commit ownership. No new session/engine factory, retry loop or schema migration.

`pcaf/_v2.py` is now aliases only, not a relocated mixed calculator/file reader.
Production consumers use canonical owners. `pcaf_v2.py` remains aliases only. Both
transitional shims are explicitly pending actual deletion at Step 13; the intentional
historical `pcaf` package facade remains v1. No legacy snapshot is upgraded.

The API retains the same paths, signatures, status/error bodies and schema union;
its PCAF handlers compose the adapter/use cases and translate conflicts to HTTP 409.
The existing helper's HTTP semantics remain as a small delegate. Snapshot save order
is still reserve, normalize, non-reserving recheck, calculate, add and commit.
Listing/read returns stored data/results without recalculation. The adapter retains
`api.db` model ownership until the separately gated persistence work (Step 11).
Non-PCAF/XBRL transport behavior is untouched; router ownership is later Step 12.

## Preservation and independent checks

Before edits, all three interpreters froze four complete mixed/reordered aggregate
cases, template/coverage ordering and 19 stateful HTTP transitions. Those references
were not regenerated after extraction or the prerequisite fix. They cover dry-run
non-reservation, repeated saves/list order, immutable frozen baselines, conflicts,
invalid requests, cross-tenant reads, and historical v1 storage. All prior 7a/7b/7c
contracts remain unchanged and pass.

AST checks establish exact original method dispatch, exposure logic after separating
group assembly, portfolio initialization/finalization/result shape, methodology and
schema metadata, template reader after its resource-location change, corrected SQL
reservation after replacing HTTP errors with application conflicts, and all non-PCAF
HTTP code. **308 protected files** remain byte-identical to the prerequisite commit,
including prior financial policies, original references, database/RLS/immutability
code, frontend, reviewed factor manifest and template bytes.

Only two prior unit/architecture files follow their newly canonical import/spy
owners; their calculation, rejection, identity and boundary assertions remain.
New application import guards reject concrete stores/files, HTTP/ORM feedback and
compatibility-shim dependencies. Use-case tests verify exact operation order and
no premature commit; real transaction tests retain rollback and concurrency checks.

## Verification

| Gate | Result |
|---|---|
| Python 3.11.18 full normal coverage suite | **2,328 passed**, 135.43 s |
| Python 3.12.16 full normal coverage suite | **2,328 passed**, 139.94 s |
| Python 3.13.18 full normal coverage suite | **2,328 passed**, 144.51 s |
| Failures / errors / skips | **0 / 0 / 0**, each interpreter |
| Real PostgreSQL isolation/security/rollback cases | **11 passed**, each interpreter |
| Ruff / formatting / migrated docstrings and annotations | Passed; final format check **275 files** |
| Strict mypy | **223 source files**, all three interpreters |
| Fresh wheel / resources / all frozen PCAF contracts / snapshot HTTP | Passed, all three interpreters |
| OpenAPI / generated TypeScript | **Byte-identical** |
| Frontend formatting / types / production build | Passed |
| Angular / public browser / workspace browser | **13 / 27 / 5 passed** |
| Factor integrity manifest | **6 datasets / 9,363 factors**, passed |
| Existing genuine demo | HTTP 200, untouched |

These are full normal single-process coverage suites. Python 3.13 emitted **82
existing SQLite ResourceWarnings**, without suppression; 3.11 and 3.12 emitted none.
No failing rollback assertion, financial reference or security gate was weakened.
The complete delivery adds 40 collected cases, including the prerequisite fix.

Reproduce with the CI lint/format/strict typing commands and normal
`python -m pytest --cov=openscope --cov-report=term-missing` on each interpreter,
with `OPENSCOPE_TEST_POSTGRES_OWNER` pointing to a real test PostgreSQL owner
connection. Then run the factor audit, API/TypeScript byte comparison, frontend
format/types/unit/build and both Playwright configurations.

Raw output is only ignored `.cache/verification/pcaf-orchestration/` and
`.cache/verification/pcaf-atomicity/`, or a separate optional evidence archive.
No raw logs, JUnit or verification dumps are tracked. The existing CI evidence guard
and regressions remain intact; strict migrated typing/docstring lint now includes
`pcaf/application` as well as domain/schema/adapter owners.

## Completion and stopping point

PCAF 7a–7d ownership is complete within the demonstrated existing feature. This does
not claim the whole architecture refactor is finished: later persistence, API/router,
CLI/importer and frontend work, actual Step 13 shim deletion and Step 15 mirrored-test
closure remain mandatory. Existing flat tests are not deleted or weakened to claim
completion. See [COMPLETION_CHECKLIST.md](COMPLETION_CHECKLIST.md).

Next is separately gated **8a**, the first disclosure/XBRL ownership milestone.
No work on that milestone is included here. PCAF remains 7 of 10 classes, with no new
methodology/assurance or inference. XBRL remains partial 2024 Set 1, 35 mappings /
20 numeric concepts, formulas disabled and `filing_compliant=false`. Local gates do
not imply hosted CI, Docker, independent Arelle, push or deployment. The genuine
demo is untouched.
