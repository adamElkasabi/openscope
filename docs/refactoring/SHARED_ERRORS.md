# Bounded migration 1a — shared error kernel

Prerequisite: `191f81b` resolved the mandatory same-session test gate.

## Changes and compatibility

| Before | Canonical implementation | Compatibility |
|---|---|---|
| `openscope/errors.py` | `openscope/shared/errors.py` | Old path re-exports the exact same class objects |

- Moved four existing exception classes, with documented package exports.
- Added stable class-level codes: `openscope.error`, `units.invalid`,
  `factors.invalid`, `gwp.unavailable`. These identify existing coarse failure
  categories; no new accounting policy or HTTP response contract is introduced.
- Updated all production and existing test callers to the canonical shared path.
- Preserved exception inheritance, messages, positional arguments, catch behavior
  and historical pickle module resolution. Tests cover old/new identity and
  serialization. The legacy shim remains intentionally pending downstream migration.
- Introduced mirrored `tests/unit/shared/` and static shared-kernel import checks.
  These enforce source imports, not a claim that the still-legacy root package
  facade has already become lightweight. Filesystem/feature/framework dependencies
  are absent from the new error implementation.
- CI enforces Google docstrings and annotations for the migrated shared package;
  normal pytest runs boundary and compatibility tests. No global debt suppression.

## Verification

| Gate | Result |
|---|---|
| Ruff check / format | Passed, 118 formatted Python files |
| Shared Google docstrings / annotations | Passed |
| Strict `mypy src tests` | Passed, 89 files |
| Normal single-process pytest | **455 passed in 65.30 s; no skips/failures/errors** |
| Actual PostgreSQL restricted-role cases | **8 passed**, included above |
| Fresh OpenAPI export | Byte-identical to checked-in contract |
| Fresh generated TypeScript, generator 7.13.0 | Byte-identical |
| Frontend Prettier / TypeScript noEmit | Passed |
| Angular unit / production build | **13 passed** / passed |
| Public demo desktop + mobile Playwright | **27 passed** |
| Authenticated workspace Playwright | **5 passed** |

Logs/JUnit/preservation assertions: evidence/shared-errors/ (local artifact: `evidence/shared-errors/`; see [evidence policy](EVIDENCE_POLICY.md)).
For the 28 changed pre-existing implementation/caller files other than the explicit
legacy shim, AST comparison confirms only import-path and top-level import-order
changes. Frontend sources, API contracts and reference inputs are unchanged.
No hosted CI, deployment, Docker or independent external-validator run is claimed.
XBRL code and reference assets were not changed.

## Next bounded work (not implemented by this checkpoint)

Continue approved shared-kernel leaves (units/GWP and pure money arithmetic), then
follow ADR-001's domain order. Keep every migration independently gated and do not
combine accounting methodology changes with structural moves. This checkpoint is
not completion of the architecture program or of the authorized traceability goal.

After the relevant application boundaries are ready, the immediate product work is:

1. **Explicit reporting profile:** distinct reporting-standard edition, transitional
   election, digital taxonomy profile and application mapping version. Persist the
   selection in immutable calculation/disclosure snapshots; validate supported
   combinations and periods, reject unsupported states, expose coverage and block
   stale exports. Revised ESRS support is a separate reference-tested milestone,
   not something inferred from the existing 2024 taxonomy or a reporting year.
2. **Activity-level evidence lineage across the organization:** immutable revisions
   linking activity → supporting documents/hash → factor/version → calculation
   snapshot → reviewer decision → disclosure fact. Tenant isolation, integrity,
   missing-evidence/review statuses, correction history and exportable audit trails
   are acceptance criteria. Changed documents/factors create new lineage rather
   than replacing historical edges. Test tampering, cross-tenant access, stale
   calculations/disclosures and correction/reversal histories.
3. **Separate coverage milestones:** revised ESRS and each remaining PCAF asset
   class need independently referenced positive/negative tests. Integrations follow
   stable ingestion/evidence contracts with reconciliation, provenance, idempotency,
   duplicate handling and explicit retry/error states.

Current disclosures remain partial (35 mappings / 20 numeric concepts; formula
completeness disabled, `filing_compliant=false`), PCAF remains 7 of 10 asset classes,
and workflow support does not constitute assurance. Supplier fake-scanner/mail and
operator-configuration limitations remain unchanged. The genuine demo is untouched.

## Subsequent shared-kernel completion

Units, GWP and pure money/file-adapter leaves are now completed in separately
verified steps. See [SHARED_KERNEL.md](SHARED_KERNEL.md) for the finished milestone,
latest **504-test** single-process result and the remaining architecture/product
boundaries. The historical results above describe the earlier error-only step.
