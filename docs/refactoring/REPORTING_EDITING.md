# Reporting and XBRL: editing guide

This is the maintainability pass over completed reporting steps 8a–8d, based on
`944a009336d83a77bce820b4ba993f0fee5281ec`. It reorganizes existing behavior; it does
not add reporting requirements, calculation methods or XBRL coverage.

## Where to make a change

Paths below are relative to `src/openscope/`.

| Concern | Owner |
|---|---|
| Report, period, row and check data contracts | `reporting/domain/models.py` |
| Inventory-to-metric calculation and missing-category semantics | `reporting/domain/metrics.py` |
| Row order, labels, references, sections, units and comparative presentation | `reporting/domain/tables.py` |
| Input validation and report assembly | `reporting/application/build_disclosure.py` |
| Readiness policy and diagnostic severity | `reporting/domain/readiness.py` |
| Basis-of-preparation text | `reporting/domain/basis.py` |
| Pinned taxonomy edition, supported concepts, dimensions and currencies | `reporting/domain/xbrl_catalog.py` |
| Source preflight, numeric formatting, context identity and ordered export facts | `reporting/domain/xbrl_facts.py` |
| Coverage explanation | `reporting/domain/xbrl_coverage.py` |
| Export/validation/bundle workflow and dependency contracts | `reporting/application/xbrl.py`, `reporting/application/ports.py` |
| CSV/Markdown/JSON, XML, bounded XML validation and ZIP writing | `infrastructure/serialization/` |
| Adapter wiring | `reporting/composition.py` |

Do not put table layout back in the workflow, add adapter imports to the domain,
or make canonical modules import the temporary root compatibility aliases.
`tests/integration/architecture/test_reporting_boundaries.py` enforces these boundaries.
The root aliases still exist intentionally; their actual deletion is Step 13.

## Editing a table section

`build_table` combines headline scopes, the sorted category union and (for ESRS)
emissions and energy sections. Helpers match those concrete sections rather than
introducing a configurable rendering framework. Edit the relevant section helper
when changing an existing label or row. Do not reorder sections incidentally.

`TableValues.row` projects the same key from current/prior/base metrics into a new
mutable `Row`. Input dictionaries are borrowed read-only, not copied or modified.
Every table build returns fresh rows so caller edits cannot affect another report.

Important existing distinctions:

- An absent period is `None`; an absent Scope 3 category in an existing period is
  zero. An explicitly unknown value remains `None`.
- Category ordering uses the union of current inventory categories and category
  keys in prior/base metrics. Do not substitute lexicographic key sorting.
- Revenue intensity rows are current-only: comparative revenue boundaries are not
  supplied to this workflow. Do not populate them from current revenue.
- Diagnostic energy rows retain their existing visibility and unknown-value rules.
- ISSB does not inherit ESRS-only totals, intensity, biogenic or energy sections.
- Metric iteration, arithmetic and rounding order must not change during cleanup.

Use direct table tests for a local presentation rule and full report contracts for
its downstream effect. Do not regenerate frozen expectations just to make tests pass.

## Editing XBRL planning or writing

`ExportFact` names the existing five tuple positions: `concept`, `context_id`,
`unit_id`, `decimals`, `text`. It is immutable and retains tuple equality, indexing
and unpacking. New plans contain named tuples; genuine pre-cleanup plan pickles
contain ordinary tuples. The XML writer deliberately unpacks either representation.
Do not replace that unpacking with attribute-only access without a compatibility decision.
Named-tuple type/repr metadata is new; serialized XML, normalized values and existing
public entry-point signatures are unchanged. This is not a claim of identical
pickle bytes for newly generated plans.

Keep preflight before planning/serialization. Context identities include dimensions,
source conflict checks and exported-fact duplicate checks are separate, base-period
dimensions remain explicit, and unit ordering remains deterministic. Decimal scale,
precision and validation error precedence are contracts, not cosmetic details.

The catalog remains **35 mappings / 25 currencies**, pinned to `esrs-set1-2024` /
`inventory-e1-v2`, with partial E1-5/E1-6 support. Export is not filing-compliant;
independent processor validation is not run in a request. Do not imply full ESRS,
iXBRL, ESEF or formula validation, and do not add runtime taxonomy downloads.

## Tests and verification

- `tests/unit/reporting/test_tables.py`: section behavior, comparative semantics,
  fresh rows, no input mutation and tuple-compatible named facts.
- `tests/integration/contracts/test_reporting_polish_contracts.py`: genuine
  pre-cleanup tuple-plan pickles plus exact old/new plan values and XML.
- Existing model/readiness/catalog/export contract suites: complete report outputs,
  errors, signatures, formats, validation and bundle evidence.
- `tests/support_reporting.py`: shared calculator-backed period fixture. Import
  helpers from support modules, never from another test module.

The new gzip fixture is intentional frozen test input captured on the pristine
baseline above, not a raw verification log. Its decompressed content was identical
on Python 3.11, 3.12 and 3.13. Existing frozen fixtures and assertions are retained.
Raw logs, JUnit and verification dumps belong in CI artifacts or ignored local storage.

```sh
ruff check .
ruff format --check .
ruff check src/openscope/reporting src/openscope/infrastructure/serialization --select D,ANN --config 'lint.pydocstyle.convention="google"'
mypy src tests
pytest tests/unit/reporting tests/integration/architecture/test_reporting_boundaries.py tests/integration/contracts/test_reporting_polish_contracts.py
pytest --cov=openscope --cov-report=term-missing
python scripts/audit_factors.py --check
```

Before accepting a cleanup, run the full suite on Python 3.11/3.12/3.13 with real
PostgreSQL configured through `OPENSCOPE_TEST_POSTGRES_OWNER`, verify installed-wheel
contracts, and retain API byte comparisons and frontend/type/build/browser gates.
See [DISCLOSURE_EXPORT.md](DISCLOSURE_EXPORT.md) for the original 8d delivery and
[COMPLETION_CHECKLIST.md](COMPLETION_CHECKLIST.md) for remaining independently gated
milestones. This pass does not close unrelated large modules or Step 15's remaining
flat-test relocation requirement.

## Verified outcome of this pass

- Full suites: **3,147 passed on each of Python 3.11.18, 3.12.16 and 3.13.18**,
  including 11 real PostgreSQL cases per interpreter; no failures, errors or skips.
- 19 additional tests; original frozen references and existing test assertions retained.
- Ruff/formatting, reporting/serialization docstring/annotation checks and strict
  mypy (253 files) pass. Installed-wheel contracts pass on all three interpreters,
  with all 143 installed Python sources matching this tree.
- OpenAPI/generated TypeScript remain byte-identical; frontend formatting, types,
  build, 13 unit tests, 27 public browser tests and five workspace browser tests pass.
- Factor audit: six datasets / 9,363 factors. Independent AST comparisons check
  extracted section bodies, row projection, workflow and fact/XML planning after
  explicitly normalizing local names and the new fact constructor; 431 other
  baseline files are byte-identical.

Python 3.13 reports 83 warnings; SQLite ResourceWarnings remain unsuppressed,
including stderr emissions outside the pytest summary. This is not a warning-free
claim. Verification is local: no hosted CI run, push, Docker build, deployment or
external Arelle rerun is claimed.
