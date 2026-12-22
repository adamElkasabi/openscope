# Planning 6b — target policy, report values and serialization

## Scope

Baseline: `b43565e5b541dd22df1edbce361abbe558f9331b`, the independently gated and
committed planning 6a checkpoint. The three pre-move reference captures from 6a
remain untouched; none were regenerated after the pathway move.

| Previous ownership | Canonical ownership |
|---|---|
| `targets.py`: Milestone, Target, LeverContribution, TargetDisclosure | `planning/domain/target_models.py` |
| `targets.py`: build, gases, milestone years, ambition, readiness, basis | `planning/domain/targets.py` |
| `targets.py`: exact JSON/CSV/Markdown renderers and formatting helpers | `infrastructure/serialization/planning_targets.py` |
| `disclosure.py`: existing Level and Check | `shared/validation.py`, exact aliases retained in disclosure and targets |
| `targets.py`: public/private lookup names and original `__all__` | Exact aliases only, no wrapper implementation |
| API/CLI composition | Direct canonical policy/value and renderer imports |

The split preserves direct function calls. There is no `BuildTargetUseCase`, new
repository/Protocol, application wrapper, or duplicate readiness vocabulary.
`TargetDisclosure.as_dict` remains an in-memory dataclass-to-mapping transformation;
formatting belongs to the serialization adapter.

### Why this small shared module exists

The accepted ADR explicitly requires planning not to import disclosure presentation
models. Both features already use the **same** `Level`/`Check` types. Moving just
those two existing value definitions inward removes the dependency without a second
model and conversion bridge. Shared owns no feature checks, thresholds, target
math, templates, report builders, renderers, loaders or framework imports. This is
not a general-purpose shared utility expansion.

### Exact behavior retained

The original 15 target definitions retain identical AST bodies and fields after
normalizing documentation only. Milestone years, scope shares, gases, target-rate
wording, materiality and gap thresholds, readiness messages/order, gross-target
basis, assumptions, null-versus-zero values and every renderer statement are
unchanged. `Level` and `Check` retain the original enum values/dataclass fields.
Everything else in `disclosure.py` is AST-identical, including all accounting metrics,
readiness policy and report rendering. Old pickle paths resolve through exact
aliases; newly written pickles use the canonical owners.

Python class/module ownership changes intentionally; field/JSON/wire contracts do
not. The original target `__all__` is unchanged. API/CLI ASTs differ only in imports
and equivalent references to the exact renderer functions. The 6a models/math,
including their exact-schema compatibility hooks, are byte-identical to 6a.

## References and guards

All **60 complete original cases** replay exactly on each supported interpreter,
including full target dictionaries and JSON/CSV/Markdown strings. They cover weak
ambition, 2030/5-year milestones, base/reporting-year mismatch, empty boundaries,
zero shares, gas ordering, missing Scope 3 targets, illustrative lever blockers,
gaps, uncertainty and contributions. The existing **15 rejection cases**, **3
schemas** and **12 genuine pre-move pickles** remain unchanged and passing.

New independent target tests add analytic milestone/absolute-value references,
inclusive 40% Scope 3 materiality tests, both sides of the existing 0.05-tonne gap
threshold, lever shares and severity ordering. Architecture tests add framework-
and disclosure-free cold target imports, three issue/target import orders, exact
old/new alias identity, original public exports and canonical API/CLI composition.
The existing planning import guard gains one allowed canonical target-model module;
no existing rejection test or guard function was changed or removed.

Preservation evidence records **268 protected files** byte-identical and all **422
pre-existing test functions** unchanged. This includes the completed 6a source,
original references, accounting, factors, classification, PCAF, XBRL, identity,
suppliers, frontend/API contracts and examples. CI extends migrated-code style to
the target alias module; prior paths and supported Python versions remain enabled.

Evidence: `evidence/planning-targets/` (local artifact: `evidence/planning-targets/`; see [evidence policy](EVIDENCE_POLICY.md)).

## Completed verification

| Gate | Result |
|---|---|
| Full pytest with coverage, Python 3.11 / 3.12 / 3.13 | **1,664 passed on each; zero failures/errors/skips** |
| Actual PostgreSQL isolation | **8 passed on each interpreter**, included above |
| Strict mypy | **185 files**, all three interpreters |
| Ruff / format / migrated Google docs and annotations | Passed on all three interpreters |
| Factor audit | **6 datasets / 9,363 factors**, passed |
| OpenAPI / generated TypeScript | **Byte-identical** |
| Prettier / TypeScript / production build | Passed |
| Angular / public browser / workspace browser | **13 / 27 / 5 passed** |
| Fresh wheel / cold imports / original captures / old pickles | Passed |
| Existing genuine demo | HTTP 200; untouched |

All 19 new 6b cases ran alongside the full existing suite; no file-by-file test
substitution or waived checks. Large raw logs/JUnit are losslessly gzip-compressed.
The Python 3.13 coverage run emitted SQLite ResourceWarnings; their exact count and
raw messages remain in verification.json/logs. No warning filter, suppression or
resource-lifecycle claim was added. Hosted CI, Docker, independent Arelle and
deployment were not rerun.

**Planning 6a–6b complete**, with two independently gated commits. No PCAF extraction
was started.

## Coverage limits — not a standards expansion

The target report still implements the original Set 1 paragraph references and
rate comparisons. It is not validated science-based target approval, comprehensive
transition-plan coverage, revised-ESRS applicability/version controls, immutable
approved planning lineage, or legal filing assurance. Editable scenario/result/report
values retain their existing limitations.

PCAF remains **7 of 10** supported classes. XBRL remains partial **2024 Set 1**,
**35 mappings / 20 numeric concepts**, formulas disabled and
`filing_compliant=false`. No new methods, taxonomy versions, facts or assurance
claims were added. External Arelle, Docker and hosted CI are not implied by local
unit/browser success. The genuine demo is not changed or restarted.

## Next boundary

Planning 6a–6b is the intended stopping point of this increment. Next is **7a**:
inspect the existing PCAF v1/v2 input/dispatch contracts and their historical
compatibility references before moving anything. Later valuation, class-specific
methods, templates and snapshot orchestration remain separately gated 7b–7d.
Do not reinterpret historical v1 inputs or combine novel accounting methods with
that structural migration.
