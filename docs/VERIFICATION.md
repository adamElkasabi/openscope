# Verification

Use [CONTRIBUTING.md](../CONTRIBUTING.md) for the current commands, supported runtimes
(Python 3.11–3.13 and Node 22), test ownership and required acceptance boundaries.
This page distinguishes recorded results from instructions and assurance limits.

## Recorded baseline

The current recorded baseline is `5e792786fb4217a3ac7147a921760815742b4c1c`
(`final-polish` on `main`). Its hosted CI run `51633240759` passed all eight jobs: Python
3.11, 3.12 and 3.13, frontend, Playwright end-to-end, a Docker build plus smoke tests,
PostgreSQL isolation and the independent Arelle XBRL validation.

The earlier Step 15 revision `1d50264048ba1a06d78f95e095c1a139214b1b52` is **no longer
resolvable**: the delivered tree was published as a squashed history, so the milestone SHAs
in this ledger and in the refactoring ledgers cannot be dereferenced. Read the table below
as recorded Step 15 results, not as a commit you can check out.

The Step 15 local results recorded at that time were:

| Gate | Recorded result |
|---|---|
| Complete single-process Python suites | 5,572 passed on each of 3.11, 3.12 and 3.13 |
| Real PostgreSQL/RLS/concurrency cases | 17 per supported Python version; zero skips |
| Resource and unraisable-exception warnings | Zero; configured as errors |
| Ruff, selected documentation/annotations, strict mypy | Passed on all three versions |
| In-memory unit import isolation | 563 passed per version; no forbidden adapters |
| Frontend units / boundary checks | 447 / 321 passed |
| Public desktop/mobile / authenticated workspace browsers | 27 / 5 passed |
| OpenAPI and generated TypeScript | Byte-identical |
| Independent offline Arelle 2.48.1 | Positive had no errors/warnings; negative rejected |
| Wheel / sdist / source ZIP | Built and checked; generated files excluded |
| Deletion-aware patch reconstruction | Exact source tree; full backend and frontend rechecked |

A local re-run of the current baseline on Python 3.11 without a PostgreSQL owner reported
5,555 passed and 17 skipped (5,572 total, the skips being the PostgreSQL/RLS cases), 98%
statement coverage, 563 isolated unit tests, 447 frontend unit and 321 boundary checks,
strict mypy over 572 files, an unchanged OpenAPI/TypeScript contract and a clean
documentation link check. A suite with PostgreSQL skipped is not PostgreSQL acceptance;
those cases are covered by the CI matrix and `postgres-isolation` jobs.

These counts are a pinned baseline, not a claim that any later edit has passed.
The final-refinement delivery report records its own executed checks and exact
revision. Raw logs, JUnit, manifests and checksums belong in ignored local storage
or CI artifacts, not in tracked documentation. See the
[evidence policy](refactoring/EVIDENCE_POLICY.md) and
[Step 15 closure](refactoring/STEP15_CLOSURE.md).

## Acceptance boundaries

- Run the complete backend suite in **one process per Python version**. Unit-only,
  collection-only and per-file runs are not substitutes.
- Set `OPENSCOPE_TEST_POSTGRES_OWNER` to an isolated test database owner. Fixtures
  create/drop schemas and restricted roles; never use a customer database.
  A suite with PostgreSQL skipped is not PostgreSQL/RLS acceptance.
- Use the single `web/playwright.config.ts`. Public and workspace modes retain
  separate databases, servers and authentication policies. On constrained hosts,
  run `E2E_MODE=public` and `E2E_MODE=workspace` sequentially from `web/`.
- Preserve independent accounting references. A comparison with the same
  implementation is not independent correctness evidence.
- Run the pinned external validator's positive **and** negative controls following
  [XBRL reproduction](XBRL_CONTROLS.md#reproduce-independent-validation).
- Validate installed packages and the extracted/reconstructed source, not just a
  working checkout with untracked dependencies or obsolete files.

## Controls and limits

Current scope is documented in [PCAF methodology](PCAF_METHODOLOGY.md),
[supplier operations](SUPPLIER_ENGAGEMENT.md), [XBRL controls](XBRL_CONTROLS.md),
[identity deployment](IDENTITY_DEPLOYMENT.md) and the [coverage audit](audit/AUDIT.md).
Passing engineering checks is not certification, a penetration test, full ESRS
filing assurance, production SMTP delivery or malware-scanner effectiveness.

The Step 15 npm audit was **not clean**: transitive development dependencies
`css-what` (moderate) and `domutils` (high) were reported. The current lockfile resolves
both (`css-what` 8.1.0, `domutils` 4.1.2) and `npm audit` reports no known
vulnerabilities at the time of writing, but registry results change independently of this
source tree. Re-run the audit rather than assuming a clean bill, and never suppress
findings.

No push, deployment or hosted CI run is implied by a local result. Attribute hosted
results only to the exact commit/run that was inspected.

## Milestone history

Earlier results retain their original scope and counts; their paths and commands
may predate the current architecture. Use the contributor guide for reproduction.

- [Audit and identity increment](VERIFICATION_HISTORY.md)
- [PCAF milestone](PCAF_VERIFICATION.md)
- [Supplier milestone](SUPPLIER_VERIFICATION.md)
- [XBRL milestone](XBRL_VERIFICATION.md)
- [Energy completeness correction](ENERGY_COMPLETENESS_VERIFICATION.md)
- [Purchased-heat correction](HEAT_ENERGY_VERIFICATION.md)
