# PCAF 7b — pure valuation policy

Baseline: `3a34f9d78b82f141314e4ff5870c4579558cd6b6` (completed 7a).
This is a structural extraction of existing behavior, not a methodology change.

## Ownership and scope

`pcaf/domain/valuation.py` now owns three framework-independent policies:

- `denominator_value`: original ordered EVIC sum, book equity/debt adjustment,
  and scalar denominator arithmetic in the valuation's own currency.
- `validate_valuation`: existing component/currency checks, positive denominator
  threshold, fallback evidence and original frozen-property date constraints.
- `validate_valuation_boundary`: existing company listing/asset-kind basis choices,
  future-date check, origination-date identity and first-accounting-date boundary.

A single read-only structural `ValuationInputs` protocol describes fields already
present on the schema. It is not another Pydantic model, copied DTO, service,
repository or generic policy registry. The currency collection is passed explicitly;
there are no schema, calculator, HTTP, persistence or file imports in the policy.
The existing lazy `value()` dispatch is retained during component validation,
including subclass behavior. The policies do not mutate their inputs.

The existing `Valuation.components`, `Valuation.value` and valuation-only block of
`Included.methodology` delegate at the original validation points. Pydantic still
owns parsing, field constraints, model identities and error wrapping. No fields,
public signatures, schema versions, discriminators or legacy defaults moved.

### Deliberately unchanged

- FX-rate selection, same-date currency conversion, portfolio/perimeter validation
  and currency/provenance inputs remain in the existing schema orchestration.
- Attribution ratios, caps/warnings, negative-equity no-allocation behavior and
  estimation remain in `pcaf/_v2.py` until separately gated **7c**.
- Snapshot persistence, atomic frozen-value locking, API routes and template I/O
  remain unchanged; their separation belongs to **7d** / later persistence work.
- No FX inference, fallback inference, valuation rebasing, new method or asset-class
  support was added. Historical v1 behavior remains intentionally historical.

## Preservation checks

Before any production edits, all three supported interpreters captured **76 valuation
cases and 95 portfolio cases** into version-specific frozen test references. They
cover all nine existing bases, invalid/missing/parallel components, currency/error
precedence, threshold and signed-equity boundaries, EVIC summation order, fallback
and frozen-date evidence, asset/basis combinations, unlisted corporate bonds and
negative-equity financial outputs. These are test inputs/expected results, not run
logs. They were not regenerated after extraction.

Independent unit tests exercise the policy using an immutable standard-library
input rather than Pydantic or calculator machinery. Import guards verify standard-
library-only ownership and reject schema/framework/calculator/persistence/I/O
feedback; cold imports include the new policy module.

Read-only AST comparisons establish exact component and denominator bodies, exact
asset/date rules after replacing schema access with explicit arguments, and an
otherwise unchanged complete v2 schema AST. **296 protected files and 440 existing
test functions** remain byte-identical, including the entire calculator, API,
transaction locking, original financial tests, frontend, examples and factor assets.
All prior 7a schema/pickle/union/reference fixtures remain unchanged and pass.

## Verification

| Gate | Result |
|---|---|
| Python 3.11.18 full normal coverage suite | **2,054 passed**, 122.47 s |
| Python 3.12.16 full normal coverage suite | **2,054 passed**, 127.33 s |
| Python 3.13.18 full normal coverage suite | **2,054 passed**, 132.48 s |
| Failures / errors / skips | **0 / 0 / 0** on each interpreter |
| Real PostgreSQL isolation/security cases | **8 passed** on each interpreter |
| Ruff lint / format / migrated docstrings and annotations | Passed; final format check **249 files** |
| Strict mypy | **201 files**, passed on all three interpreters |
| Fresh-wheel contracts/resources/cold imports | Passed on all three interpreters |
| Factor integrity manifest | **6 datasets / 9,363 factors**, passed |
| OpenAPI and generated TypeScript | **Byte-identical** |
| Frontend formatting / TypeScript / production build | Passed |
| Angular / public browser / workspace browser | **13 / 27 / 5 passed** |
| Existing genuine demo | HTTP 200, untouched |

These are full single-process suites with the normal coverage command, not only
collection or focused/sharded substitutes. Python 3.13 emitted **83 existing SQLite
ResourceWarnings**, recorded without suppression; 3.11 and 3.12 emitted none.
No assertions, references or supported-version gates were weakened.

Reproduce with the CI lint/format/strict typing commands; run
`python -m pytest --cov=openscope --cov-report=term-missing` on each supported
interpreter with `OPENSCOPE_TEST_POSTGRES_OWNER` pointing to a real test PostgreSQL
owner connection. Run `python scripts/audit_factors.py --check`, export and compare
OpenAPI/TypeScript, then the frontend format/types/unit/build and both Playwright
configs. The new direct and frozen-contract tests are included in normal pytest.

Raw output belongs only in ignored `.cache/verification/pcaf-valuation/` or a
separate evidence archive, never tracked source. See
[EVIDENCE_POLICY.md](EVIDENCE_POLICY.md).

## Stopping point and remaining work

This milestone stops before **7c, attribution/estimation**, and does not claim that
`pcaf/_v2.py`, schema orchestration or persistence has been fully separated.
Large modules and mixed flat tests are acceptable only during migration: Step 13
must actually delete compatibility shims after consumer migration, and Step 15 must
finish the mirrored test layout. See [COMPLETION_CHECKLIST.md](COMPLETION_CHECKLIST.md).

PCAF remains **7 of 10** supported classes under the existing pinned edition, not
full-standard coverage or assurance. XBRL remains partial 2024 Set 1, **35 mappings /
20 numeric concepts**, formulas disabled and `filing_compliant=false`. Hosted CI,
Docker, independent Arelle validation, push and deployment are not implied by local
gates. The genuine demo is not modified or restarted.
