# Domain-model ownership — COMPLETE (ADR-001 step 2)

Baseline: `1394bf9` (completed shared-kernel milestone). This is a bounded
structural migration, not an accounting, reporting-profile or snapshot redesign.

## Canonical ownership

| Former `openscope.models` type | Canonical module |
|---|---|
| `Scope`, `Scope3Category`, `CalculationMethod`, `Scope2Method`, `EnergySource` | `openscope.shared.reporting` |
| `FactorStatus`, `EmissionFactor` | `openscope.factors.domain.models` |
| `ActivityRecord`, `EmissionResult` | `openscope.accounting.domain.models` |

Each new module/package has documented explicit exports. Factor values depend only
on shared identifiers and Pydantic validation; accounting records consume factor
status and shared identifiers. They do not import HTTP, ORM, files, CLI, registry
loaders or application services. Source-boundary tests reject outward/reversed
imports and dynamic loader escape hatches. These static checks do not claim to
prove arbitrary side-effect freedom; legacy root/factor package initializers remain
outside this migration and are not yet lightweight.

Production consumers no longer import model types from `openscope.models` or the
root convenience facade. Direct legacy-model imports in existing tests were updated;
root-facade tests remain as public-library compatibility coverage. The root library's
intentional public export list is unchanged. The new import guard enforces these
consumer rules in CI alongside the existing shared-kernel guard.

## Compatibility and deliberate mutability scope

- `openscope.models` is a thin identity-preserving alias module, not a duplicate
  implementation. Existing public class checks and historical pickle globals
  resolve to the canonical types. New pickles record canonical module locations.
- Serialized enum values, all 15 category labels, model fields/defaults, validators,
  numerical constraints, provenance/mix data and property arithmetic are preserved.
- Added Google-style docs for previously undocumented enums/properties. Standalone
  Pydantic schemas gain descriptions for `Scope`, `Scope2Method`, `FactorStatus`;
  the `ActivityRecord` description gets normal punctuation/wording. Regression
  tests explicitly enumerate these documentation-only differences; every other
  schema field/constraint must exactly match the pre-migration capture.
- **Exported OpenAPI and regenerated TypeScript remain byte-identical.** No API
  schema or frontend source edits were needed.
- Enums are immutable identifiers. `EmissionFactor` retains its existing field-
  frozen Pydantic behavior with a mutable nested `gases` dictionary; it is **not**
  labelled a deeply immutable audit snapshot. `ActivityRecord` and `EmissionResult`
  remain editable working records. Source input dictionaries are defensively
  copied as before. Deep snapshot immutability must be explicitly implemented and
  reference/compatibility-tested with later calculation/evidence snapshot contracts,
  not slipped into a behavior-preserving move.
- No speculative `shared.validation` abstraction was created: existing Pydantic
  validation exceptions and messages are unchanged; there is no owned shared
  validation-issue model to move in this slice.

## Tests and preservation

New mirrored tests live under `tests/unit/shared/`, `tests/unit/factors/domain/`,
`tests/unit/accounting/domain/`, `tests/integration/architecture/` and
`tests/integration/contracts/`. The pre-migration fixture captures exact schemas,
enum values/labels, serialized model instances and **genuine old-module pickles**
from the baseline before implementation. It is a compatibility fixture, not a new
regulatory reference or an independent methodology assertion.

Regressions cover scope/category/method consistency, period ordering, spend-year
precedence, nonfinite/negative values, generation mix, provenance and upstream IDs,
field freeze, editable records, trace/default retention, tonne conversion, public
identity, JSON/pickle roundtrips and three fresh-process import orders. Boundary
negative cases cover frameworks, filesystem, legacy facades and reversed dependencies.

Preservation manifest (local artifact: `evidence/models/preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)): all **9 moved class
ASTs** and the category-label table are identical excluding documentation; **32
existing caller modules** are AST-identical excluding imports/documentation; all
**281 pre-existing test function bodies/decorators** remain under that same import-
only normalization. **70 tracked frontend/reference/factor-data files** are byte-
unchanged. No reference fixture was edited or test weakened.

## Verified gates

| Gate | Result |
|---|---|
| Ruff check and format | Passed, 143 Python files |
| Scoped Google docs / annotations | Passed; CI scope extended to model packages |
| Strict `mypy src tests` | Passed, 112 source/test files |
| Normal single-process pytest | **577 passed in 70.85 s; zero failures/errors/skips** |
| Actual PostgreSQL restricted-role cases | **8 passed**, included above |
| Fresh OpenAPI + generated TypeScript | Byte-identical |
| Frontend Prettier / TypeScript noEmit | Passed |
| Angular unit / production build | **13 passed** / passed |
| Public desktop/mobile Playwright | **27 passed** |
| Authenticated workspace Playwright | **5 passed** |
| Built-wheel isolated imports/compatibility/data/calculation | Passed |

The wheel smoke test imported every moved model module and the legacy alias module
from the wheel (not source), loaded baseline JSON and historical pickles, verified
class identity, loaded bundled factors and calculated **22.98 kg CO2e**, preserving
100 kWh and `(0.5, 0.2, 0.3)` supply mix in the smoke case.

Full logs, JUnit and verification JSON (local artifact: `evidence/models/verification.json`; see [evidence policy](EVIDENCE_POLICY.md)) are
tracked under evidence/models/ (local artifact: `evidence/models/`; see [evidence policy](EVIDENCE_POLICY.md)). Hosted CI, Docker, deployment and
an external Arelle run are not claimed; XBRL implementation/assets were not changed.
The genuine demo on port 8000 was not modified or restarted.

## Completion boundary and next approved step

**ADR row 2 is complete.** The next approved milestone is factor-registry separation
(row 3): in-memory registry/edition policy and consumer-owned ports separated from
CSV/bundled-data adapters, with resource packaging and factor hashes preserved.

The wider architecture, explicit reporting-edition/transitional/taxonomy/mapping
controls, immutable calculation snapshots and organization-wide activity-to-evidence-
to-disclosure lineage are still pending. Revised ESRS and remaining PCAF methods stay
separate, reference-tested milestones. No additional accounting/filing coverage,
assurance, production readiness or real scanner/mail capability is claimed.


## Subsequent factor milestone

The next step above has since completed separately: [factor registry and adapters](FACTORS.md).
Its **624-test** normal session passed, including 8 real PostgreSQL cases. The prior
model-only verification above remains the historical result for its commit.
