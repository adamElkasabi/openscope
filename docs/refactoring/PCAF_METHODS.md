# PCAF 7c — existing attribution and estimation policies

Baseline: repaired revision `3e38122f1c4b4f07bf72ef17c6226f33c99a358f`.
This is a structural extraction, not new methodology or assurance.

## Ownership

`pcaf/domain/estimation.py` owns the existing reported, physical, economic,
building, vehicle and optional Scope 3 formulas and their evidence-derived scores.
It retains ordered physical aggregation, process Scope 1, separate fuel/electricity
units, revenue versus direct balance/turnover proxies, area versus per-building
statistics and all five vehicle quality levels. Inputs are parsed scalar values
plus one read-only physical-activity protocol, not another DTO/model hierarchy.

`pcaf/domain/attribution.py` owns the existing uncapped attribution ratio and ordered
financial warnings, negative-equity equity-investment no-allocation branch,
conservative unknown-vehicle-origination branch, direct-proxy multiplier, optional
Scope 3 multiplication/error and separately disclosed sovereign supplementary
arithmetic. It reuses the existing read-only valuation protocol without copying
models or duplicating valuation arithmetic.

The existing public `method_values(e, p)` signature, tuple return shape and alias
identity remain unchanged. Its adapter still selects the already validated method
using the original schema types and performs explicit currency conversion. The
existing denominator `value()` then FX-rate call order remains in orchestration;
the pure policy receives that explicitly converted denominator. There is no FX
lookup, schema/framework dependency, persistence, factor lookup or file I/O in the
new policies. Parent-package imports retain the existing facade behavior; boundary
checks verify no additional framework loading and no v2/calculator/HTTP feedback.

## Exact behavior retained

- No silent cap above 100%; the same warning and issue are emitted in the same order.
- Negative book equity remains zero in the denominator; unlisted-equity investments
  in negative-equity entities retain the existing zero attribution.
- Direct economic estimates retain a **None** attribution ratio, not fabricated 100%.
- Missing vehicle origination values retain conservative 100%, or zero if repaid.
- Missing Scope 3 remains distinct from measured zero, with separate coverage/quality.
- Sovereign gross emissions, LULUCF-inclusive supplements and consumption estimates
  remain separate. Supplements are not netted into core financed totals.
- Parsing, eligibility, validation messages, JSON schemas, financial perimeter,
  dates, FX, snapshot locking and historical v1 semantics are unchanged.

## Pre-change evidence and independent checks

Before any production edits, **170 cases on each supported interpreter** were
frozen: **164 complete accepted calculations/public method tuples and 6 exact
rejections**. Every supported method, zero and over-one balances, vintage warnings,
negative equity, separate Scope 3 scores/FX, sovereign supplements, mixed quality
weights, exclusions, numerical extremes and combined warning order are represented.
The contracts assert complete JSON serialization order and scalar/tuple types,
not just totals. These references were not regenerated after extraction.

Independent unit tests use plain immutable standard-library inputs and explicit
arithmetic/score expectations, without schema/calculator imports. Architecture tests
reject schemas, frameworks, calculator feedback, persistence and I/O. The original
7a/7b fixtures and original financial assertions remain untouched and still pass.

Read-only AST comparisons verify **10 formula/behavior groups**, including exact
ordered physical aggregation, return tuples and scores, building/vehicle formulas,
turnover arithmetic, ratio/negative-equity/warning order, Scope 3 errors and
multiplication, direct multipliers and sovereign supplementary expressions after
explicit argument substitution. Coverage/methodology/template functions are
AST-identical. **304 protected files** remain byte-identical, including every
preexisting schema, valuation policy, API/locking implementation, test, frontend,
example and reviewed factor/template asset.

## Verification

| Gate | Result |
|---|---|
| Python 3.11.18 full normal coverage suite | **2,288 passed**, 134.59 s |
| Python 3.12.16 full normal coverage suite | **2,288 passed**, 137.09 s |
| Python 3.13.18 full normal coverage suite | **2,288 passed**, 135.23 s |
| Failures / errors / skips | **0 / 0 / 0**, each interpreter |
| Real PostgreSQL isolation/security tests | **8 passed**, each interpreter |
| Ruff / formatting / migrated documentation and annotation lint | Passed; final format check **258 files** |
| Strict mypy | **208 source files**, all three interpreters |
| Fresh wheel / all frozen PCAF contracts / resources / cold imports | Passed, all three interpreters |
| OpenAPI / generated TypeScript | **Byte-identical** |
| Frontend formatting / types / production build | Passed |
| Angular / public browser / workspace browser | **13 / 27 / 5 passed** |
| Factor integrity manifest | **6 datasets / 9,363 factors**, passed |
| Existing genuine demo | HTTP 200, untouched |

These are full normal single-process coverage suites, not focused/sharded
substitutes. Python 3.13 emitted **82 existing SQLite ResourceWarnings**, without
suppression; 3.11 and 3.12 emitted none. No existing assertion, reference or gate
was weakened. The new tests add **217 collected cases** to the repaired baseline.

Reproduce with the CI lint/format/strict typing commands and normal
`python -m pytest --cov=openscope --cov-report=term-missing` on each interpreter,
with `OPENSCOPE_TEST_POSTGRES_OWNER` pointing to a real test PostgreSQL owner
connection. Then run the factor audit, API/TypeScript byte comparison, frontend
format/types/unit/build and both Playwright configurations. New frozen/direct and
boundary tests are included in normal pytest.

Raw output stays only in ignored `.cache/verification/pcaf-methods/` or a separate
optional archive, never tracked source. See [EVIDENCE_POLICY.md](EVIDENCE_POLICY.md).

## Stop before 7d

`pcaf/_v2.py` intentionally remains transitional orchestration: FX adaptation,
aggregation/perimeter coverage and weighted-quality assembly, issue/result/trace
formatting, methodology coverage and template reading still live there. The template
reader means it is **not** a pure-domain module. Snapshot use cases/adapters and
remaining orchestration ownership belong to separately gated **7d**; no database
locking or template/snapshot work is claimed by 7c.

The evidence-guard repair and regression tests remain intact. Delivery includes a
Git bundle and binary-capable patch against the repaired baseline, verified to
reconstruct the exact committed tree; a ZIP alone is not the update mechanism.
Step 13 must actually delete remaining compatibility shims after consumer migration;
Step 15 must finish the mirrored test layout. Large remaining modules are not final
closure. See [COMPLETION_CHECKLIST.md](COMPLETION_CHECKLIST.md).

PCAF remains **7 of 10** supported asset classes under the existing pinned edition,
not complete coverage or assurance. XBRL remains partial 2024 Set 1, **35 mappings /
20 numeric concepts**, formulas disabled and `filing_compliant=false`. No hosted CI,
Docker, independent Arelle, push or deployment is implied by local verification.
The genuine demo is untouched.
