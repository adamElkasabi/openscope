# PCAF 7a — explicit historical schemas and version dispatch

Baseline: `a93d6a1` (evidence hygiene), following planning completion `2f5a72b`.
This is an ownership/dispatch extraction, not new PCAF methodology coverage.

## Ownership

| Previous location | Current owner |
|---|---|
| `pcaf.py` asset identifiers | `pcaf/domain/models.py` |
| `pcaf.py` unversioned inputs/validation | `pcaf/schemas/v1.py` |
| `pcaf.py` historical supplied-emissions calculation | `pcaf/legacy/v1.py` |
| `pcaf_v2.py` evidence-bearing inputs/validation | `pcaf/schemas/v2.py` |
| Repeated HTTP v1/v2 calculation branch | `pcaf/dispatch.py`, one direct typed function |
| Remaining unsplit v2 methods/coverage/template reader | `pcaf/_v2.py`, explicitly transitional until 7b–7d |
| Historical library imports/pickles | `pcaf/__init__.py` and temporary `pcaf_v2.py` aliases |

The old `pcaf.py` file is gone, replaced by the real feature package. Its small
intentional public facade keeps `Portfolio`, `Exposure` and `calculate` **v1**;
it does not reinterpret historical callers as v2. Version-aware consumers use the
explicit schemas and dispatcher. `pcaf_v2.py` contains aliases only, with deletion
required at Step 13 per [completion checklist](COMPLETION_CHECKLIST.md).

No extra repository, unused port or application wrapper hierarchy was added. The
new dispatcher accepts already validated v1/v2 objects, calls exactly one original
calculator with the same object, and rejects unvalidated mappings instead of
inferring a version or attempting a loose-schema fallback.

## Preservation

- All **30 original class/function definition ASTs** and **19 constants/type aliases**
  retain their fields, validators, defaults, arithmetic, method/coverage policy and
  messages. Normalization permits documentation and narrowly scoped schema metadata.
- `schemas/_compat.py` keeps class docstrings from adding schema descriptions. Two
  Portfolio core-schema reference prefixes preserve the existing collision-qualified
  public OpenAPI names while Python class/pickle ownership is canonical. It changes
  reference metadata, not field validation. Complete schema/union comparisons and
  byte-identical OpenAPI/TypeScript gates enforce the distinction.
- The existing template reader's relative path is adjusted for its new location;
  the root JSON asset bytes are unchanged and checked from an installed wheel.
- The API retains the same union order, frozen-valuation checks, reservation/locking,
  transaction boundaries, persistence and history behavior. Only canonical schema/
  function references and the exact two-branch dispatch extraction differ.
- **279 protected files** and all **430 existing test functions** are unchanged.
  Accounting, classification, planning, factors, disclosure/XBRL, security/suppliers,
  frontend/API contracts and original references were not edited.

### Pre-move references

Before source edits, each supported interpreter captured **63 full normalized-input
and result cases**, **42 rejection cases**, **22 complete model schemas**, **8 union
selection/rejection cases**, **22 genuine old pickles**, and the original union/asset
schemas, coverage matrix and templates. The exact per-version fixtures remain frozen
under `tests/integration/contracts/fixtures/pcaf-before-*.json.gz` (about 49 KiB each).
They are authoritative regression inputs/expected outputs, not execution logs.

All complete outputs replay exactly: no expected numbers were rewritten or numeric
tolerances widened. Existing independent synthetic references for every claimed
method remain unchanged. New tests cover dispatch identity/no fallback, historical
v1 status, explicit unsupported-class exclusions, pure-schema boundaries and cold
import orders without the v2 calculator, templates, HTTP or database frameworks.

## Verification

**7a complete**, with full single-process coverage runs, not file-by-file substitution:

| Gate | Result |
|---|---|
| Python 3.11.18 / 3.12.16 / 3.13.18 | **1,853 passed each; zero failures/errors/skips** |
| Actual restricted-role PostgreSQL isolation | **8 passed on every interpreter**, included above |
| Ruff / format / migrated Google docs and annotations | Passed on all three versions |
| Strict mypy | **198 files**, all three versions |
| Fresh installed-wheel contracts/resources/cold imports | Passed on all three versions |
| Factor manifest | **6 datasets / 9,363 factors**, passed |
| OpenAPI / generated TypeScript | **Byte-identical** |
| Frontend formatting / TypeScript / production build | Passed |
| Angular / public browser / workspace browser | **13 / 27 / 5 passed** |
| Existing genuine demo | HTTP 200, not modified or restarted |

The Python 3.13 coverage run emitted **83 SQLite ResourceWarnings**; they
are recorded without suppression and are not resolved by this structural change.
No test was skipped or relaxed. The existing normal full-suite CI command remains,
now with JUnit publication as an artifact.

Raw output is only in ignored `.cache/verification/pcaf-schemas/` and a separate
optional evidence archive, **not tracked source**. See [evidence policy](EVIDENCE_POLICY.md).
Hosted CI, Docker, independent Arelle and deployment were not rerun.

## What remains

`pcaf/_v2.py` deliberately remains one unsplit existing implementation; it still
contains the template file reader and is **not** a pure-domain completion claim.
Next is **7b, valuation policy**, then separately gated class-specific attribution/
estimation (7c), and template/snapshot orchestration and adapters (7d). The schemas'
existing valuation checks are retained, not newly reinterpreted in this move.

Remaining root shims, large modules, importers/`io.py`, API/CLI/frontend and mixed
flat test layout are still pending under the explicit completion checklist. Step
13 must actually delete the shims; Step 15 must finish the mirrored test layout.

PCAF remains **7 of 10** supported classes with the existing pinned third edition,
not complete standard coverage or assurance. No new valuation rule, FX/provenance
inference, proxy method or legacy upgrade was introduced. XBRL stays partial 2024
Set 1: **35 mappings / 20 numeric concepts**, formulas disabled,
`filing_compliant=false`. Hosted CI, Docker, independent Arelle validation and
deployment are not implied by local verification. The genuine demo is untouched.
