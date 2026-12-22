# Planning 6a — models and pathway math

## Bounded extraction

Baseline: `bc8bda654f42f00e1046c9aa84e8922e4452f396` (supported-Python CI repair).

| Original ownership | Canonical ownership |
|---|---|
| `pathway.py`: selector, lever, scenario, result records, default rates | `planning/domain/models.py` |
| `pathway.py`: capital recovery factor, merit order, interactions, trajectories, seeded simulation | `planning/domain/pathways.py` |
| `pathway.py`: original import/pickle lookup names | Exact aliases only, including existing private helpers |
| API/CLI/target-report imports of pathway values/math | Direct canonical imports; bodies otherwise unchanged |

No filesystem, framework, serialization, repository or application wrapper was added
to planning. The existing `run` function is directly callable in-memory domain math;
a local seeded RNG is sufficient. There is no unused Protocol or empty application
layer. No new shared module is needed for this checkpoint.

### Semantics retained

Merit ordering uses stand-alone MAC then lever ID; interaction abatement applies to
remaining tonnes. Scope 2 uses the inventory's market-based headline plus existing
location-only fallback, never both methods. Ramp timing, capital recovery, growth,
linear/clipped targets, triangular reductions, uniform growth draws, percentile
interpolation, target tolerances and RNG draw order are unchanged.

Models/results remain editable working values. This move does not make them
immutable approved targets or validate a business's assumptions. Existing validation,
mutable default-rate dictionary, horizon/ID rules and legacy error types/messages are
preserved, not newly hardened. SBTi rate comparisons are indications, not validation.
No standards, reporting-version or scenario-method coverage was expanded.

Public Python classes/methods have Google-style documentation and strict annotations.
`Lever` and `Scenario` previously had no JSON schema descriptions: two explicit local
Pydantic metadata hooks retain that absence while allowing Python class docstrings.
These hooks remove only generated class descriptions, not field descriptions,
validation or data. Exact captured schemas and generated OpenAPI byte comparison
check the compatibility effect. No ignored style/type errors were introduced.

## Original references and independent tests

Before **any** source move, the unchanged implementation was run on Python 3.11.18,
3.12.16 and 3.13.18. Each version has its own immutable, losslessly gzip-compressed
capture in `tests/integration/contracts/fixtures/planning-before-<version>.json.gz`:

- **60 complete cases**: all result arrays/groups/levers plus downstream target
  dictionaries and exact JSON/CSV/Markdown output. Includes empty/zero inventories,
  overlapping/tied/unmatched levers, starts before/after target, partial ramps,
  growth/uncertainty, full/zero reduction, zero discount, long horizon and clipped
  targets, dual-reporting fallback, selectors/descriptions, milestone/readiness/gas
  branches and 36 deterministic synthetic seeded combinations.
- **15 invalid scenarios**: original structured Pydantic errors, including years,
  horizon, simulation bounds, duplicate IDs, reductions, ramps, costs and lifetimes.
- **3 complete JSON schemas** and **12 genuine pre-move pickles**: planning inputs,
  results, target/report/check/severity values, not fabricated legacy module names.

The captures are exact per supported interpreter: no extra snapshot approximation
was introduced after the CI rounding repair. They also freeze the downstream target
behavior for the next checkpoint, without moving its code yet. The read-only capture
script/source/fixture hashes are recorded in the evidence manifest.

New independent synthetic tests compute overlap from `100*(1-r)^2`, dual-reporting
reference totals, annuity discounting, and Monte Carlo draws/quantile interpolation
without calling the engine's private helpers. AST allowlist guards reject disclosure,
frameworks, files, serialization, legacy facade feedback and dynamic I/O. Fresh
interpreter tests verify disclosure/framework-free cold imports and exact aliases.

## Preservation

The preservation check compares **all 14 original definition ASTs** with their new
owners, normalizing only docstrings and the two explicit schema metadata assignments.
Calculation/validation statements, model fields and defaults are unchanged. API/CLI
and the still-legacy target module differ only in imports. **259 protected files**
and **410 existing test functions** are unchanged; all pre-move fixture hashes match.
Frontend, API contracts, examples, factors, PCAF, XBRL, identity and supplier policies
were not edited. CI extends the migrated-code docstring/annotation check to planning
and the pathway aliases without removing earlier paths or Python matrix entries.

Evidence: `evidence/planning-pathways/` (local artifact: `evidence/planning-pathways/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Completed verification

| Gate | Result |
|---|---|
| Full pytest with coverage, Python 3.11 / 3.12 / 3.13 | **1,645 passed on each; zero failures/errors/skips** |
| Actual PostgreSQL isolation | **8 passed on each interpreter**, included above |
| Strict mypy | **178 files**, all three interpreters |
| Ruff / format / migrated Google docs and annotations | Passed on all three interpreters |
| Factor audit | **6 datasets / 9,363 factors**, passed |
| OpenAPI / generated TypeScript | **Byte-identical** |
| Prettier / TypeScript / production build | Passed |
| Angular / public browser / workspace browser | **13 / 27 / 5 passed** |
| Fresh wheel, cold imports and all original planning/report captures | Passed |

Raw logs/JUnit (losslessly gzip-compressed where large), preservation and exact
per-version results are under the evidence directory. The Python 3.13 coverage run
also reports SQLite ResourceWarnings; they are retained, not suppressed or repaired
by this structural checkpoint. See verification.json for the count.

**Step 6a complete.** Step 6b starts only after this fully green checkpoint is
committed. Hosted CI, Docker, external Arelle and deployment were not rerun; no
XBRL source changed. The genuine demo is untouched. No PCAF extraction is included.
