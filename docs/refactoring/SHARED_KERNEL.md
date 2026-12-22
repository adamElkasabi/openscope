# Shared-kernel milestone — COMPLETE (ADR-001 steps 1a–1d)

This follows the completed [shared-errors migration](SHARED_ERRORS.md).
No accounting methods, emission factors, regulatory coverage or API contracts are
expanded by this milestone. Each leaf receives its own full gates before the next.

## 1b — physical units — complete

- Canonical implementation: `src/openscope/shared/units.py`.
- `openscope.units` retains explicit identity-preserving public aliases.
- Engine, inventory and CLI consume the shared kernel directly.
- Original tests moved to `tests/unit/shared/test_units.py`, retaining all test
  functions, parameters and assertions. Additional compatibility tests cover frozen
  values, old/new identities, pickle import resolution and currency dimensions.
- Public Google-style documentation and explicit exports added. No arithmetic,
  conversion constants, unit/currency support or exception messages changed.
- Verification: Ruff check/format, Google docstrings/annotations, strict mypy
  (91 files), normal single-process pytest **458 passed**, including all **8 real
  PostgreSQL** cases, zero skips/failures/errors. Fresh OpenAPI and generated TS
  byte-identical. Prettier, TypeScript, Angular **13 unit tests** and production
  build passed; **27 public-demo + 5 authenticated Playwright** passed.
- Evidence and preservation manifest (local artifact: `evidence/shared-units/`; see [evidence policy](EVIDENCE_POLICY.md)): pure implementation
  AST comparison excludes documentation/imports/exports only; frontend, reference
  and dataset bytes unchanged. No hosted CI or deployment claimed.

## 1c — GWP — complete

- Canonical `shared/gwp.py`; historical `openscope.gwp` exports remain exact aliases.
  Root library facade, engine and importers now consume the shared implementation.
- Preserved both complete 20-gas tables, assessment identifiers, default basis,
  fossil/biogenic methane distinction, CO2e pseudo-gas, lookup normalization and
  exact exception behavior. No new gas, GWP value or methodology introduced.
- Added mirrored GWP tests for existing reference values, isolated sorted result
  lists, invalid basis/missing gas, public identities and pickle resolution.
- Ruff/format and shared Google docs/annotations passed; mypy **93 files** passed;
  normal single-process pytest **472 passed**, including **8 actual PostgreSQL**
  cases, zero skips/failures/errors. Fresh OpenAPI/generated TS byte-identical;
  Prettier/TypeScript/production build, **13 Angular unit**, **27 public + 5
  authenticated browser tests** passed.
- Evidence and full-table AST preservation (local artifact: `evidence/shared-gwp/`; see [evidence policy](EVIDENCE_POLICY.md)).

## 1d — money arithmetic and file adapters — complete

- Pure values/arithmetic: `src/openscope/shared/money.py`, with no filesystem,
  framework or infrastructure imports. Engine now consumes this implementation.
- CSV adapters: `src/openscope/infrastructure/files/money.py`. CLI loads the
  input tables explicitly and injects them into the pure normalizer.
- `openscope.money` is a transitional facade, not another calculation engine:
  historical `FXTable`/`PriceIndex` subclasses retain `from_csv`, subclass
  construction and overridden `add`; the legacy normalizer keeps convenience
  defaults. All arithmetic is inherited from the canonical kernel. New canonical
  classes are not claimed identical to these legacy subclasses; the shared error
  remains an exact identity alias. Legacy objects remain valid canonical inputs.
- Kept mutable builder tables deliberately: no claim that these are immutable
  reporting/evidence snapshots. No FX/index data bundled or inferred; operation
  order, precision, trace text/source labels and validation semantics preserved.
- Moved original pure FX/normalization tests to `tests/unit/shared/`; original CSV
  regression to `tests/integration/infrastructure/files/`. Accounting integration
  cases remain in the legacy suite until accounting migration. Added isolated
  math, missing-data, parser, duplicate, source, legacy subclass and pickle tests.
- Strengthened the shared import guard to a small pure-standard-library allowlist;
  15 negative cases reject framework, I/O, infrastructure, relative legacy imports
  and dynamic loader escape hatches. This is a static guard, not proof against
  all possible Python side effects. CI checks Google docs/annotations on migrated
  shared, infrastructure and the legacy money facade without ignoring old debt.
- Ruff check/format **131 files**, Google docs/annotations, strict mypy **100
  source/test files** passed. Normal single-process pytest **504 passed in 66.60s**,
  including **8 real restricted-role PostgreSQL tests**, zero skipped/failed/errors.
- Fresh OpenAPI and generated TypeScript byte-identical. Prettier/TypeScript,
  Angular **13 unit tests**, production build, **27 public + 5 authenticated
  browser tests** all passed after this final leaf.
- Built a wheel with no dependency resolution/build isolation. In isolated Python,
  imported every moved/compatibility module from the wheel, loaded bundled factors
  and calculated a real gas-factor result (**53.1171 kg CO2e** for the smoke case).
- Evidence (local artifact: `evidence/shared-money/`; see [evidence policy](EVIDENCE_POLICY.md)) includes JUnit, full logs, wheel smoke and
  the machine-readable milestone summary (local artifact: `evidence/shared-money/milestone-verification.json`; see [evidence policy](EVIDENCE_POLICY.md)).
  Pure arithmetic AST and extracted CSV row/parse AST are unchanged. All 269
  pre-existing test function bodies/decorators from the preceding leaf remain,
  apart from the explicitly stronger boundary check and the CSV call-site update.
  Frontend/reference/dataset files are byte-unchanged.

## Milestone boundary and remaining work

**Done:** ADR-001's shared-kernel leaf milestone (errors, units, GWP, pure money and
money file adapters), with each step separately gated. The final target tree will
receive shared reporting enums/validation values when their owning models migrate;
empty speculative modules were not created.

**Not done:** the overall architecture program. The next approved step is models
(row 2), then factors and the remaining domain/application boundaries. Temporary
public compatibility shims are intentionally retained until downstream migration;
the root package facade is not yet lightweight. No deployment or hosted CI claimed.

Explicit reporting-standard edition/transitional/taxonomy/mapping controls and
organization-wide activity → document/hash → factor/version → calculation snapshot
→ reviewer → disclosure lineage remain separate pending product milestones, as
recorded in [SHARED_ERRORS.md](SHARED_ERRORS.md). This structural milestone does
not implement those features or expand ESRS/PCAF coverage, filing compliance,
assurance, scanner/mail capability or production/operator readiness. The genuine
live demo was neither modified nor restarted.


## Subsequent model milestone

The next architecture step described above has since been completed separately:
[domain-model ownership (ADR row 2)](MODELS.md). Its normal single-process gate is
**577 passing tests**, including 8 real PostgreSQL cases. The earlier shared-leaf
results in this ledger remain the historical evidence for those commits.
