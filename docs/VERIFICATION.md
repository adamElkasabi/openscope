# Verification

Use [CONTRIBUTING.md](../CONTRIBUTING.md) for the current commands, supported runtimes
(Python 3.11–3.13 and Node 22), test ownership and required acceptance boundaries.
This page distinguishes recorded results from instructions and assurance limits.

## Recorded baseline: Step 15

The completed Step 15 source revision is
`1d50264048ba1a06d78f95e095c1a139214b1b52`. Its local results were:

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
`css-what` (moderate) and `domutils` (high) remained reported. Do not describe the
project as vulnerability-free or silently suppress audit findings. Registry
results can change independently of this source tree.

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
