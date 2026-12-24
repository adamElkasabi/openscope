# E1-5 energy completeness correction

> **Milestone history:** the counts and original paths below describe that increment,
> not the current tree. For current acceptance commands and test ownership, use
> [verification](VERIFICATION.md) and [the contributor guide](../CONTRIBUTING.md).

Corrective patch against published XBRL baseline `2991fc7` (whose tree is identical to
local XBRL milestone `75cba79`). This correction is local until separately published;
no hosted CI result for this patch is claimed. The original synthetic XBRL acceptance
did not establish correctness at the partial-energy-coverage boundary.

## Defect and decision

`bool(mix_basis)` established only that *some* electricity had a mix. It did not
establish complete electricity coverage, and it ignored unclassified purchased heat.
Renewable energy was a known subtotal, but its disclosure row and its share used that
subtotal as a complete numerator. A warning did not prevent XBRL emission.

The correction gates the **source values before export**, rather than using warning
severity as the safety mechanism or blocking unrelated emissions export:

| Recorded energy boundary | Source totals and renewable share | Physical energy total / intensity | Direct fuel components |
|---|---|---|---|
| All quantities and source mixes known | Populated | Populated (intensity needs revenue) | Populated |
| Some electricity or purchased heat unclassified | **Null / omitted from XBRL** | Retained if quantities known | Retained if quantities known |
| Some energy content unavailable | **Null / omitted from XBRL** | **Null / omitted** | **Null / omitted** |

Source totals above include fossil, nuclear, renewable and purchased renewable energy.
The same calculation gate runs on **current, prior and base** inventories independently.
Warnings identify the affected year and explain withholding. Coverage reports exclude
withheld periods from `populated_periods`; source-disclosure JSON preserves nulls.
Actual XML emission omits nulls, not valid zeros, and the evidence bundle retains the
same source values and XML.

`EnergyMix.electricity_undetermined` now measures unclassified physical MWh against
classified MWh in `mix_basis`, not against sums of rounded source shares. `_split_known`
requires no undetermined electricity/heat and no missing energy-content lines.
`renewable` and `renewable_purchased` now return `float | None`, intentionally changing
the Python-library contract for incomplete inventories. `renewable_known` and
`renewable_purchased_known` explicitly expose known subtotals for investigation. Raw
components and `EnergyMix.total` remain known amounts, not completeness assertions;
they must not be substituted for disclosure totals when quantities are missing.
The known undetermined-MWh diagnostic remains unmapped, not an E1-5 total.

For the original 3,500 MWh example, 1,000 MWh certified renewable energy and 500 MWh
unclassified electricity no longer produce a 28.571% renewable share. The share,
renewable total, fossil total, nuclear total and purchased-renewable total are null.
The 3,500 MWh physical total and known 2,000 MWh fossil fuel component remain available.

## Verification evidence

- Full backend results (local artifact: `audit/energy_completeness_test_results.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)): **434 passed,
  0 failures, 0 errors, 0 skipped**, including all **8 real PostgreSQL** isolation,
  concurrency and workflow cases. Fresh pytest process per file, unchanged assertions.
- **18 new regression cases** in `tests/test_energy_completeness.py`: two partial-coverage
  site arrangements; 12 period/defect combinations; complete split recovery and zero
  preservation; sub-rounding unknown energy; authenticated HTTP disclosure, tagging,
  XML, validation and bundle consistency; fully certified electricity without residual mix.
- The old known-only-share expectation in `tests/test_energy.py` was corrected explicitly.
- Ruff check, Ruff formatting, mypy (51 source files), factor-manifest audit
  (6 datasets / 9,363 factors), and `git diff --check` passed.
- Regenerated OpenAPI compared byte-identical with `web/openapi.json`: no HTTP schema
  shape change. No frontend code changed; frontend/build/browser suites were not rerun
  for this correction.
- Broad Arelle rerun (local artifact: `audit/energy_fix_broad_xbrl_validation.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)): **105 facts**, no
  errors/warnings offline with pinned official Set 1 taxonomy and UTR. The deliberately
  broken unit reference was detected (`xbrl.4.6.2:numericUnit`).
- Incomplete-energy Arelle run (local artifact: `audit/energy_completeness_external_validation.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)):
  **31 facts**, current partial electricity / prior unclassified heat / base missing
  energy content; no errors or warnings offline. XML SHA-256:
  `6eb1655f00ccf5c4de60a234208323004c3951b2133cfb2e4495e74a9b6e4ae3`.

The local PostgreSQL cluster initially defaulted to SQL_ASCII and produced driver
setup errors. The final acceptance URL explicitly sets `client_encoding=utf8`; no
application assertions or PostgreSQL tests were skipped or weakened to address that.

## Reproduction

Install the project development dependencies and the pinned `xbrl-validation` extra.
Use only an isolated PostgreSQL test database with an owner role for the test harness:

```sh
pytest tests/test_energy_completeness.py tests/test_energy.py tests/test_aib.py tests/test_eea.py
export OPENSCOPE_TEST_POSTGRES_OWNER='postgresql+psycopg://OWNER@HOST/TEST_DB?client_encoding=utf8'
python scripts/verify_backend.py --report docs/audit/energy_completeness_test_results.json
ruff check .
ruff format --check .
mypy src
python scripts/audit_factors.py --check
```

Prepare the pinned taxonomy/cache/UTR as in [XBRL verification](XBRL_VERIFICATION.md),
then run `scripts/verify_xbrl.py` with `--output
 docs/audit/energy_fix_broad_xbrl_validation.json` and the same package/cache/UTR paths.
To reproduce the sparse instance from the regression fixture:

```sh
PYTHONPATH=tests python - <<'PY'
from pathlib import Path
from test_energy_completeness import inventory
from openscope.disclosure import Period, build
from openscope.xbrl import to_xbrl
p = Path('.cache/xbrl-validation/incomplete-energy.xbrl')
p.parent.mkdir(parents=True, exist_ok=True)
d = build(Period(inventory('partial'), 2026, 'AR6'),
          prior=Period(inventory('heat'), 2025, 'AR6'),
          base=Period(inventory('missing'), 2024, 'AR6'))
p.write_text(to_xbrl(d, 'SYNTHETIC-ENTITY', 'https://example.org/entities'))
PY
rm -f .cache/xbrl-validation/incomplete-energy.validation.xml
XDG_CONFIG_HOME="$PWD/.cache/xbrl-validation/config" arelleCmdLine \
  --file .cache/xbrl-validation/incomplete-energy.xbrl \
  --packages "$PWD/.cache/xbrl/ESRS-Set1-XBRL-Taxonomy.zip" \
  --cacheDirectory "$PWD/.cache/xbrl/fresh-arelle-cache" --workOffline \
  --validate --formula none --utr --utrUrl "$PWD/.cache/xbrl/utr.xml" \
  --logFile .cache/xbrl-validation/incomplete-energy.validation.xml
```

Inspect the Arelle log for validation completion and zero error/warning entries;
process exit status alone is not sufficient. The library/HTTP regressions additionally
assert absence of unsafe facts, which XML schema validity alone cannot establish.

## Scope and standards caveats

This is still alpha, recorded-inventory accounting requiring human boundary/evidence
review. Missing activities, self-generated non-fuel renewables, incomplete factor
source classifications and organization-level completeness are not certified by this
gate. The fix does not claim full ESRS formula completeness, assurance or ESEF filing
readiness. Arelle formulas remain disabled.

Only the **2024 Set 1 taxonomy profile** is supported. The revised standards entered
into force **10 November 2026**; calling their September taxonomy a draft does not
make the standards a draft. Revised standards applicability, final digital taxonomy
and ESEF tagging framework are separate matters. See the primary legal reference
and transitional dates in [XBRL controls](XBRL_CONTROLS.md).
