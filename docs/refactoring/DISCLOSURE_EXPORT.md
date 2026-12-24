# Disclosure 8d — report construction, export/validation and evidence adapters

Baseline: `b7b492ef19f94b183cca8767c4ff68041c010102` (completed 8c).

## Phase 8a–8d ownership closure

| Responsibility | Canonical owner |
|---|---|
| Mutable report/row/period/framework values | `reporting/domain/models.py` |
| Existing emissions/energy/revenue metrics | `reporting/domain/metrics.py` |
| Readiness/energy/Category 3/edition checks | `reporting/domain/readiness.py` |
| Basis-of-preparation policy | `reporting/domain/basis.py` |
| Pinned profile/mapping catalog | `reporting/domain/xbrl_catalog.py` |
| Row mapping coverage and limitations | `reporting/domain/xbrl_coverage.py` |
| Preflight, exact numeric conversion and immutable fact/context planning | `reporting/domain/xbrl_facts.py` |
| Complete ESRS/ISSB report construction | `reporting/application/build_disclosure.py` |
| Export, generated-subset validation report and bundle workflows | `reporting/application/xbrl.py` |
| Consumer-owned XML writer/validator/evidence contracts | `reporting/application/ports.py` |
| Existing JSON/CSV/Markdown report rendering | `infrastructure/serialization/disclosure.py` |
| Namespace/context/unit/fact XML serialization | `infrastructure/serialization/xbrl_xml.py` |
| Bounded network-free supported-subset XML validation | `infrastructure/serialization/xbrl_validation.py` |
| Source/metadata JSON formatting and in-memory ZIP | `infrastructure/serialization/xbrl_bundle.py` |
| Concrete in-memory adapter wiring | `reporting/composition.py` |

`disclosure.py`, `xbrl.py` and `xbrl_catalog.py` are now **aliases only**, with no
remaining report/export/check/formatting implementations. All production and
verification-script consumers use canonical owners. Legacy imports, helper aliases,
class identities/pickles and public call signatures remain compatible. Five narrow
F401 annotations retain renamed private helpers without changing star-import
exports or adding wrappers. These shims still require **actual deletion at Step
13**; they are not the final architecture.

The application imports only pure policies and its consumer-owned typed ports,
never concrete XML/JSON/ZIP/framework/ORM adapters. Domain cannot import application,
serialization, filesystem/network loaders, API/CLI or root shims. Immutable plans
contain only tuples and frozen context values, detached from mutable source rows.
Adapters receive reviewed plans; source preflight/fact checks finish before adapters
run. Composition wires the real implementations; independent fake-port tests prove
the workflow boundaries and failure ordering are actually exercised.

## Preserved semantics

- Report construction and JSON/CSV/Markdown output, rows/references/order, readiness,
  basis and financial/revenue validation are unchanged.
- Exact Decimal scaling/precision, gross-value restrictions, dimensions, context IDs,
  year ordering, duplicates/conflicts, units and fact ordering are retained.
- Supported-subset validator behavior is unchanged, including unsafe/oversized XML
  rejection, namespace/schema/identifier/context/unit/dimension/numeric/accuracy
  diagnostics. It is not a general XBRL processor or formula-completeness claim.
- Export fails closed when generated XML has validator errors. Validation reports
  retain exception envelopes, warnings, digest and coverage semantics.
- Bundle evaluation remains XML, strict source JSON, coverage JSON, a second export
  for the validation report, catalog JSON, then ZIP. The five member names/order,
  JSON formatting, strict source `allow_nan=False`, metadata policy and compression
  remain unchanged. ZIP timestamps are not a deterministic contract.
- Namespace registration now belongs exclusively to the XML adapter; invalid source
  plans do not invoke adapters. No caller-visible output/error policy is changed.

Only the existing allowlisted `esrs-set1-2024` profile and reviewed subset are
supported. No new taxonomy/methodology, automatic download, full ESRS coverage,
iXBRL/ESEF package or filing-compliance assertion is introduced. Existing
`filing_compliant=false`, `independent_processor=not_run_in_request` and formula
limitations remain honest. The explicit pinned Arelle verification script is an
operator/CI verification harness, not a request-path dependency; it now calls the
canonical composition entry point. A live independent processor run is not implied
by local supported-subset validation.

## Pre-edit references and independent preservation

Before source edits, each interpreter captured 28 exact export-failure cases and
validation-report envelopes, 19 XML validation cases (including unsafe/oversized
input and corrupted supported instances), six complete CLI outputs and public
signatures. Existing 8a/8b/8c fixtures remain unchanged: 236 report/metric/render
cases, 272 readiness/basis/helper/report cases, 66 downstream catalog/export cases,
45 taxonomy rejections and genuine old report/mapping pickles per interpreter.

New workflow tests independently assert no adapter calls for invalid sources,
fail-closed validator errors/no digest, source-encoding failure precedence, exact
double-export/evidence sequence, ordered five-member payloads, and deeply immutable
plans. Architecture guards close all three old roots, reject runtime shim imports,
and enforce application/domain/port separation and cold imports.

Independent AST checks preserve 12 moved functions exactly (ignoring docstrings and
normalizing method binding), plus the fact-planning loop after replacing its XML
context block, the context block after plan-field substitution, complete unit/fact/
XML emission after plan-field substitution, and the complete ZIP writer block.
**412 other existing files** are byte-identical outside the explicit root/wiring/
boundary-test/ADR/checklist allowlist, including all previous policy/reference code.
No prior test assertions or frozen references were deleted or weakened to pass.

## Completed local gates

| Python | Full suite | Real PostgreSQL cases | Duration |
|---|---:|---:|---:|
| 3.11.18 | 3,128 passed | 11 | 178.85 s |
| 3.12.16 | 3,128 passed | 11 | 185.78 s |
| 3.13.18 | 3,128 passed | 11 | 175.92 s |

All runs have zero failures/errors/skips. Python 3.13 pytest reports 83 warnings;
SQLite ResourceWarnings remain unsuppressed, including an additional stderr
emission outside that summary. This is not a warning-free claim.

Ruff/formatting, migrated-domain/adapter docstring/annotation checks and strict mypy
(249 files) pass. Fresh-wheel contracts for the whole phase pass on all interpreters.
The factor manifest passes for six datasets/9,363 factors. OpenAPI and generated
TypeScript remain byte-identical. Frontend formatting/types/production build pass,
together with 13 unit tests, 27 public browser cases and five workspace browser cases.
This gate adds 72 tests; phase 8a–8d adds 800 tests in total.

## Reproduce verification

```sh
ruff check .
ruff format --check .
ruff check src/openscope/reporting src/openscope/infrastructure/serialization --select D,ANN --config 'lint.pydocstyle.convention="google"'
mypy src tests
pytest tests/integration/contracts/test_disclosure_export_contracts.py tests/unit/reporting tests/integration/architecture/test_reporting_boundaries.py
pytest --cov=openscope --cov-report=term-missing
python scripts/audit_factors.py --check
```

Run the full suite on Python 3.11/3.12/3.13, supplying the existing
`OPENSCOPE_TEST_POSTGRES_OWNER` configuration for real PostgreSQL cases. Fresh-wheel,
generated API byte comparisons, complete frontend/type/build and both browser
projects are separate acceptance gates. Existing CI migrated-domain style coverage
already includes reporting and all infrastructure adapters.

Raw logs/JUnit/preservation dumps remain ignored or separately archived; frozen test
inputs/expected results are intentional tracked dependencies. No hosted CI, push,
deployment, Docker build or external Arelle execution is claimed. **The disclosure/
XBRL phase 8a–8d is complete for existing functionality**, not an assertion that
remaining identity/supplier/persistence/API/frontend work, Step 13 shim deletion or
mandatory Step 15 remaining-flat-test closure is complete.

## Follow-up maintainability pass

The behavior-preserving reporting cleanup separates pure table sections from report
assembly, introduces tuple-compatible named export facts, and shares calculator
fixtures without cross-test imports. Use [REPORTING_EDITING.md](REPORTING_EDITING.md)
for the current ownership map, editing rules and compatibility details. The local
results above describe the original 8d delivery, not the follow-up verification.
