# PCAF milestone verification

> **Milestone history:** the counts and original paths below describe that increment,
> not the current tree. For current acceptance commands and test ownership, use
> [verification](VERIFICATION.md) and [the contributor guide](../CONTRIBUTING.md).

Base: `e9bd9392aced811d168af85620cff4aa6a3bc571` (audit/identity increment).
Branch: `milestone/pcaf-methodology`. This increment follows the agreed sequence and does
not add supplier or XBRL functionality.

## Executed results

| Check | Result |
|---|---|
| All backend test files, fresh process per file, real PostgreSQL configured | **349 passed, 0 failures, 0 errors, 0 skipped** |
| New method/reference/negative tests, included above | **102 passed** |
| New HTTP persistence/tenant/frozen-baseline tests, included above | **2 passed** |
| PostgreSQL 17.7 restricted-role isolation/concurrency file, included above | **6 passed** |
| Independent class/method reference templates | **36**, each validated against hand-derived expected numbers |
| Angular production build | Passed |
| Frontend unit suite | **13 passed** |
| Desktop/mobile/accessibility browser suite | **27 passed** |
| Authenticated PCAF, MFA and prior workspace workflows | **3 passed** against the final compiled build |
| TypeScript application type check | Passed |
| OpenAPI / generated TypeScript | Regenerated with the versioned models, annual periods and new routes |
| Prettier source check | Passed |
| Ruff check / format | Passed |
| Mypy | Passed; **47 source files** |
| Bundled factor manifest | **6 datasets / 9,363 factors** unchanged |
| Python wheel packaging check | Built successfully; includes `openscope/pcaf_templates.json` |

Per-file totals: pcaf_test_results.json (local artifact: `audit/pcaf_test_results.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)). The backend runner
uses independent pytest processes per file to bound retained app/factor registries on this
2 GB sandbox; it does not alter assertions, select a smaller test subset, or skip PostgreSQL.
The earlier 244-test audit/identity results are retained separately for historical evidence.

## Milestone acceptance matrix

| Requirement / pass criterion | Evidence | Status |
|---|---|---|
| Pin an actual standard edition/document before method changes | Official Part A 2025 PDF reviewed; URL/revision/SHA-256 embedded in results/matrix | Pass |
| Asset-specific inputs, not seven interchangeable denominator labels | Discriminated company/project/building/vehicle/sovereign records; listing/instrument/country/sector checks | Pass for documented seven classes |
| Explicit dated exposure/currency/origination/valuation inputs | Required money snapshots, valuation components, annual emissions period and rejection tests | Pass |
| Prevent incorrect method-specific valuation dates | Historical origination accepted; future/current-date substitutions rejected; fallback baselines checked | Pass |
| Explicit currency conversion and provenance | Dated source-bearing FX, known codes, rate direction, missing/extra/duplicate/stale rejection, mixed-currency numeric cases | Pass |
| Broader estimation, not supplied emissions alone | Corporate/project energy, production and three economic variants; building metered/label/statistical/average; vehicle fuel/distance variants | Pass for declared matrix |
| Method/quality provenance, including independent Scope 3 quality | Derived method scores, assurance references, separate known-Scope-3 weighting and numeric tests | Pass |
| Coverage reflects full financial perimeter | Included + excluded balances reconcile; known zero differs from missing; exclusions carry reasons; per-class outputs | Pass within submitted perimeter |
| Financial exceptions are explicit | Listed-business EVIC, private corporate bond basis, negative equity treatment, total-assets/project fallback, vehicle unknown value, above-one ratios | Pass |
| Frozen property fallback survives concurrent writers | Unique tenant ledger + immutable ORM/PG policies; two concurrent conflicting saves produce exactly 201 + 409 | Pass on real PostgreSQL |
| Identity/isolation cannot regress with the new ledger/routes | Existing auth/MFA, raw-SQL RLS, pool reset and supplier capability tests plus new tenant/frozen-ledger tests | Pass |
| Dashboard/API/save/reload/download actually work | Real-browser mortgage label calculation, invalid-date rejection without save, snapshot reload/download, prior workspace flow | Pass |
| Honest coverage instead of complete-standard claims | Runtime/UI/docs expose unsupported classes/methods; `filing_compliant` always false | Pass |
| Full support for every current-edition asset/method | New three classes and listed additional options are not calculated | **Not claimed / still unsupported** |

## Independent numerical evidence

Reference inputs and constants live in `tests/reference/pcaf_v2_cases.json`, separate from
the production calculator. The expected values were hand-derived, not recorded by calling
the implementation. For example:

- Reported company/project: 100 / 1,000 × (1,000 + 200 + 3,000) = **420 tCO₂e**.
- Corporate energy: 1,000 litres × 2 kg/litre / 1,000 + 1 tonne process emissions,
  times 0.1 = **0.3 tonnes Scope 1**; 10,000 kWh × 0.2 kg/kWh / 1,000 × 0.1 =
  **0.2 tonnes Scope 2**.
- Revenue estimate: 5,000 × (0.1 Scope 1 + 0.02 Scope 2) × 0.1 = **60 tonnes**.
- Direct asset estimate: 100 outstanding × (0.1 + 0.02) = **12 tonnes**, no invented ratio.
- Turnover estimate: 100 × 2 × (0.1 + 0.02) = **24 tonnes**.
- Building label/statistical area: 100 m² × 10 kWh/m² × (0.1 + 0.2) kg/kWh / 1,000 ×
  0.1 = **0.03 tonnes**. Different evidence yields scores 3/4; average-building method
  uses 1,000 annual kWh and score 5.
- Hybrid vehicle: 10,000 km / 100 × 6 litres × 2.5 kg/litre / 1,000 × 0.1 =
  **0.15 tonnes Scope 1**; 10,000 / 100 × 10 kWh × 0.2 kg/kWh / 1,000 × 0.1 =
  **0.02 tonnes Scope 2**.
- Sovereign: 0.1 × 1,000 production = **100 tonnes excluding LULUCF**; separate net
  LULUCF −100 gives **90 tonnes including LULUCF**; consumption 1,400 gives a separate
  **140-tonne** metric, not an addition to production totals.
- FX: USD 100 × 0.5 EUR/USD / EUR 500 = **0.1 attribution**. EUR 50 excluded alongside
  EUR 50 included produces **50% coverage**, not 100%.

Tests also reject unsupported asset/method combinations, wrong economic sector/geography,
missing assurance/provenance, unknown currencies, future/short periods, conflicting money
components, wrong units and non-finite values. Extreme bounded numeric cases serialize
without NaN/Infinity. Century/factor vintages are not inferred or silently rebased.

## Reproduction

```sh
pip install -e '.[dev]'
ruff check . && ruff format --check . && mypy src
python scripts/audit_factors.py --check
# Use an isolated test-owner URL; random test schemas/roles are created and dropped.
export OPENSCOPE_TEST_POSTGRES_OWNER='postgresql+psycopg://.../openscope_test'
python scripts/verify_backend.py --report docs/audit/pcaf_test_results.json
cd web
# Node 22 must be on PATH for parent AND worker processes.
npm ci
npm run gen:api
npx prettier --check 'src/**/*.{ts,css}'
npx tsc --noEmit -p tsconfig.app.json
npx ng test --watch=false
npx ng build
npx playwright install chromium
npx playwright test
E2E_MODE=workspace npx playwright test
```

## Limits of this evidence

The tests establish implemented arithmetic and controls, not authenticity of institution-
supplied activity, valuation, assurance, factor or FX evidence. Synthetic templates are not
regulatory examples. The engine cannot detect omissions from both declared perimeter and
rows. It cannot identify the same property after callers change its stable ID/origination
key. No external security assessment, hosted GitHub CI run or real customer-data deployment
is implied. Docker image rebuilding was not part of this local verification.

See [methodology and explicit unsupported coverage](PCAF_METHODOLOGY.md). PCAF 2025 has
three additional unimplemented asset classes; optional and specialized methods remain
unsupported. No full-standard or filing-compliance claim is made. The next implementation
milestone is **supplier evidence/delivery/history/controlled incorporation**, then broader XBRL.
