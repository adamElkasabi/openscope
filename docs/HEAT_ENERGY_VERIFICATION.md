# Purchased-heat double-counting correction

> **Milestone history:** the counts and original paths below describe that increment,
> not the current tree. For current acceptance commands and test ownership, use
> [verification](VERIFICATION.md) and [the contributor guide](../CONTRIBUTING.md).

## Confirmed defect

Before this correction, `energy_mix()` selected one physical electricity basis per site,
but added every heat result. The regression fixture with **100 MWh location-based heat
and the same 100 MWh market-based heat** therefore produced **200 MWh** total energy.
At 10 million revenue, energy intensity was 20 instead of **10 MWh per million**.
Six of the first 12 new regressions failed on the old implementation, including the
current/prior/base disclosure and XML test. No expected accounting values were changed
to accommodate the defective behavior.

## Correction and boundaries

- For Scope 2 purchased heat/steam/cooling, use location-based rows where present at
  a site; otherwise use market-based rows. Sum legitimate rows **within** the selected
  method. Do not count the two reporting methods as separate physical consumption.
- Select the heat basis **independently of electricity**. Location-based electricity
  must not suppress market-only heat at the same site, or vice versa.
- Base selection on row presence, not positive energy quantity. A zero location-based
  heat record is still present. Missing energy content still withholds disclosure
  totals/intensity under the preceding completeness gate; do not silently replace it.
- Keep heat source mix **undetermined**. Fixing double counting is not evidence that
  fossil/nuclear/renewable shares are known. Those source totals and renewable share
  remain withheld as before.
- Do not change Scope 2 GHG accounting, taxonomy mappings, API schema or source-mix
  precedence. Scope 3 remains outside own-operations energy totals.

This is **site-level physical-basis selection, not meter/contract/period reconciliation**.
Multiple distinct meters or periods need consistent site/boundary inputs; equal site
MWh do not establish equivalence. Existing unequal Scope 2 dual-boundary checks remain
blocking for XBRL, and the new regression explicitly verifies that unequal heat totals
cannot be exported. Those existing checks aggregate Scope 2 site energy, not separate
carrier/meter/period ledgers, so offsetting carrier errors can remain undetected. No
new claim of complete boundary matching or independently assured accounting is made.

## Verification

- **13 new regressions** in `tests/test_heat_energy.py`: dual, single-method, absent-site,
  multiple-site, multiple-row, mixed electricity/heat, explicit zero, missing-content,
  mismatched dual-boundary and three-period disclosure/XML behavior.
- The three-period test asserts **100 / 80 / 60 MWh**, not 200 / 160 / 120; current
  intensity is **10**, source totals remain null, and actual XBRL energy facts are
  **60 / 80 / 100**. Scope 2 location and market GHG totals each remain 20 tCO2e.
- Full backend acceptance (local artifact: `audit/heat_energy_test_results.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)): **447 passed,
  0 failures, 0 errors, 0 skipped**, including all **8 real PostgreSQL** tests.
  Fresh pytest process per file with unchanged assertions.
- Ruff check/formatting, mypy (51 source files), and `git diff --check` passed.
- Live workspace demo restarted with corrected backend. A synthetic **Energy demo —
  dual-reported heat (counted once)** inventory returned **100 MWh**, intensity **10**
  at 10 million EUR revenue, null renewable share, `ready=true`, and HTTP 200 XBRL.
- No new independent Arelle or frontend full-suite run was performed for this narrow
  calculation correction. XML values are asserted directly; earlier processor results
  must not be interpreted as independent assurance of these accounting calculations.

Reproduce the focused boundary tests with:

```sh
pytest tests/test_heat_energy.py tests/test_energy.py tests/test_energy_completeness.py
```

For the full suite, configure an isolated PostgreSQL owner URL as described in
[the preceding completeness verification](ENERGY_COMPLETENESS_VERIFICATION.md), then:

```sh
python scripts/verify_backend.py --report docs/audit/heat_energy_test_results.json
ruff check .
ruff format --check .
mypy src
```

## Coverage is not assurance

The application still has **35 XBRL mappings across 20 numeric concepts**, not full ESRS
coverage; formula evaluation remains disabled and `filing_compliant=false`. PCAF covers
the original **seven of ten** asset classes of the pinned standard. See
[XBRL controls](XBRL_CONTROLS.md) and [PCAF methodology](PCAF_METHODOLOGY.md).

Authentication, mandatory-MFA defaults and RLS implementation do not configure a
production operator's restricted database roles, maintained antivirus, email transport,
scheduled workers, encryption keys or backups. See [identity deployment](IDENTITY_DEPLOYMENT.md)
and [supplier operations](SUPPLIER_ENGAGEMENT.md).

Supplier incorporation remains a **company-level allocated estimate**, not a product
cradle-to-gate footprint. Validation, traceability and immutable history help review;
they do not establish complete upstream boundaries, appropriate allocation, source
accuracy, independent assurance or regulatory acceptance. Independent accounting
reference cases and reviewer sign-off remain necessary before reliance.
