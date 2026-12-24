# openscope

**[Contributor guide](CONTRIBUTING.md)** · **[Fork repository](https://github.com/adamElkasabi/openscope)** · [Case study](docs/case-study.md) · [Documentation](docs/README.md) · [Roadmap](ROADMAP.md) · [Security policy](SECURITY.md)

[![CI](https://github.com/adamElkasabi/openscope/actions/workflows/ci.yml/badge.svg)](https://github.com/adamElkasabi/openscope/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
![GHG Protocol](https://img.shields.io/badge/GHG%20Protocol-Scope%201%20%7C%202%20%7C%203-2e7d32)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-261230)](https://github.com/astral-sh/ruff)
![Typed: mypy strict](https://img.shields.io/badge/typed-mypy%20strict-informational)

**Open-source, auditable carbon accounting.** A Python engine for calculating GHG Protocol
Scope 1, 2 and 3 emissions, where every number can be traced back to its activity data,
emission factor, unit conversion and GWP.

> Status: **alpha (v0.15.0, this fork)**: core engine, official factor datasets (**UK DESNZ 2024, 2025 and
> 2026**, about 2,670 factors each, matched to each activity's year, and **US EPA supply chain factors v1.3**, 1,016 spend-based factors) plus an
> importer for **EU residual mixes (AIB)**, Scope 3 Category 3 derived from Scope 1 and 2, an
> **AI-assisted Scope 3 spend classifier** with human review and an audit trail, a
> **decarbonisation pathway simulator** (MACC, science-based targets, Monte Carlo), **ESRS E1-4,
> E1-5 and E1-6 and IFRS S2 disclosures** (targets, energy mix, biogenic CO2) with readiness
> checks, and a **web dashboard** (FastAPI + Angular).
>
> This fork adds closed-by-default identity with MFA/recovery and PostgreSQL RLS,
> versioned PCAF estimation/valuation/FX controls, supplier evidence and controlled inventory
> incorporation. XBRL now has explicit taxonomy selection, 35 reviewed E1-5/E1-6 metric
> mappings, dimensional Scope 3 tagging, validation and evidence bundles. It remains
> explicitly **not** complete filing compliance. See [XBRL controls](docs/XBRL_CONTROLS.md).
> See [supplier operation](docs/SUPPLIER_ENGAGEMENT.md) and [verification](docs/SUPPLIER_VERIFICATION.md).
>
> New here? The **[case study](docs/case-study.md)** follows a fictional company from its
> purchase ledger to an ESRS climate disclosure.

![openscope dashboard](docs/images/dashboard-overview-light.png)

## Dashboard

**No live deployment of this fork is advertised.** Run it locally or deploy your own private
instance; never upload confidential supplier evidence to a public/shared demo.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/adamElkasabi/openscope)
&nbsp;See [docs/deployment.md](docs/deployment.md) for hosting notes.

```bash
docker build -t openscope .
docker run -p 8000:8000 -v openscope-data:/data openscope
# Private by default: follow docs/IDENTITY_DEPLOYMENT.md to migrate/provision; API docs at /docs
# Shared samples only (never confidential):
# docker run -p 8000:8000 -e OPENSCOPE_PUBLIC_DEMO=1 openscope
```

| | |
|---|---|
| **Overview**: scope totals, Scope 2 dual reporting, Scope 3 by category, hotspots, data quality, disclosure warnings | **Line explorer**: every calculated line with its step-by-step audit trail |
| **Scope 3 review**: accept / override / exclude classified ledger lines; every decision is audit-logged and teaches supplier memory | **Pathways**: abatement levers, MACC, science-based targets and Monte Carlo uncertainty |
| **Disclosure**: ESRS E1-6 / IFRS S2 tables, readiness checks, CSV/Markdown/JSON export | **Emission factors**: search bundled factor editions with source and GWP basis |

![Scope 3 review queue](docs/images/dashboard-review.png)

### Decarbonisation pathways

![Pathway simulator](docs/images/dashboard-pathways.png)

Model abatement levers (heat pumps, fleet electrification, renewable electricity, supplier
engagement…) against your inventory:

* **Marginal abatement cost curve**: levers in merit order, cost per tCO2e from capex
  annualised with the capital recovery factor plus opex. Overlapping levers never abate the
  same tonne twice.
* **Science-based targets**: linear absolute contraction, set separately for Scope 1+2 and
  Scope 3 (SBTi near-term minimums by default: 4.2 %/yr and 2.5 %/yr), because a plan can hit
  the combined total while missing one of them.
* **Uncertainty**: Monte Carlo over lever effectiveness (triangular low/likely/high) and BAU
  growth, giving P10–P90 bands and the probability of meeting each target.

```bash
openscope pathway examples/uk_demo_activities.csv --scenario examples/pathway_demo_scenario.json \
    --dataset desnz --gwp AR5 --derive-cat3
```

The demo scenario's costs and reductions are **illustrative assumptions** and are flagged in the
UI.

**ESRS E1-4 targets.** The scenario's target becomes the E1-4 GHG emission reduction target
disclosure: base year and value, target values for 2030 and every 5 years after, the reduction
against the base year, the share of each scope in the combined Scope 1+2 target, the gases
covered, how the rate compares with the SBTi near-term minimum, and each lever's contribution
in tCO2e and as a share of the planned reduction. Readiness checks flag a missing 2030 value,
rates below the SBTi minimum, a plan that falls short, and illustrative levers. It is shown on
the pathway page and exported as Markdown, CSV or JSON:

![ESRS E1-4 targets](docs/images/dashboard-e1-4.png)

```bash
openscope pathway examples/uk_demo_activities.csv --scenario examples/pathway_demo_scenario.json \
    --dataset desnz --gwp AR5 --derive-cat3 --year 2025 --e1-4 md --out e1-4.md
```

### Climate disclosure (ESRS E1-6 · IFRS S2)

![Disclosure](docs/images/dashboard-disclosure.png)

Turns inventories into the GHG emissions table each framework asks for:

* **ESRS E1-6**: gross Scope 1 and the share under regulated ETS (§48), Scope 2 location- and
  market-based (§49), total and significant Scope 3 categories (§51), totals (§52), GHG
  intensity per net revenue (§53), with prior-year and base-year comparison.
* **ESRS E1-5 energy consumption and mix**: fossil, nuclear and renewable energy (MWh), the
  renewable share and energy intensity. Net calorific values are derived from the DESNZ
  dataset itself, and certificate-backed renewable electricity is counted once per site. The
  rest of the electricity is split using the generation mix published with the factor (AIB
  residual mixes) or a mix you enter.
* **Biogenic CO2** reported outside the scopes, from DESNZ's outside-of-scopes factors.
* **IFRS S2 §29(a)**: absolute gross Scope 1, 2 (location-based, plus market-based for
  contractual instruments) and 3 with categories.
* **Readiness checks**: what an assurance provider would raise (illustrative factors and
  calculation errors block; non-AR6 GWPs, Scope 2 grid-average fallback, missing revenue,
  electricity or heat with an undetermined source mix and lines without energy content warn;
  unreported Scope 3 categories, biogenic CO2 and self-generated renewables are noted).
* A **basis of preparation** generated from the calculation metadata, and CSV, Markdown and
  JSON export.

```bash
openscope disclose examples/uk_demo_activities.csv --prior examples/uk_demo_activities_2024.csv \
    --dataset desnz --derive-cat3 --year 2025 --net-revenue 12500000 --currency GBP \
    --ets-share 0 --grid-mix 40,15,45   # fossil,nuclear,renewable % where the factors publish no mix
```

References are to ESRS Set 1 (Delegated Regulation (EU) 2023/2772) and IFRS S2. The EU Omnibus
simplification may change ESRS; check the version that applies to your reporting period.

**Stack:** FastAPI · SQLAlchemy (SQLite, Postgres-ready) · Angular 22 (standalone components,
signals, zoneless) · Tailwind CSS · Apache ECharts · TypeScript types generated from the
OpenAPI spec · one Docker image. Charts use a palette validated for colour-vision deficiency,
with direct labels, a table view for every chart, and light and dark themes.

<details><summary>Dark mode</summary>

![openscope dashboard, dark mode](docs/images/dashboard-overview-dark.png)
</details>

<details><summary>Local development (without Docker)</summary>

```bash
pip install -e ".[dev]"
uvicorn openscope.interfaces.api.app:app --reload          # API on :8000 (docs at /docs)
cd web && npm ci && npm start                    # Angular on :4200, proxies /api
npm run gen:api                                  # regenerate TS types after API changes
```
Set `OPENSCOPE_LLM=1` and `ANTHROPIC_API_KEY` to enable Claude classification in the UI.
Configuration is documented in [`infrastructure/system/settings.py`](src/openscope/infrastructure/system/settings.py).
</details>

## Why

Carbon accounting is a data problem dressed up as a reporting problem. Disclosure regimes
such as the EU CSRD/ESRS E1, ISSB IFRS S2 and California SB 253 all require GHG inventories
that are **complete, consistent and assurable**. Most of the tools used today are spreadsheets
or closed SaaS products whose calculations can't be inspected.

openscope's design principles:

| Principle | How it shows up |
|---|---|
| **Traceability** | Every result carries a human-readable audit `trace` of each calculation step |
| **Factor provenance** | Factors are versioned CSV with source, year, region and a `status` (`reference` / `illustrative` / `custom`) |
| **Correct units** | Dimension-checked unit conversions; currencies are never converted implicitly |
| **GWP flexibility** | Per-gas factors are converted with IPCC AR5 or AR6 GWPs at calculation time |
| **Scope 2 dual reporting** | Location- and market-based totals are kept separate and never double-counted |
| **Real datasets** | Official DESNZ 2025 factors bundled; importer for future editions |
| **Spend normalisation** | FX + price-year deflation for spend-based (EEIO) factors, fully traced |
| **Data quality** | 1–5 score per line item (GHG Protocol / PCAF-style), emissions-weighted for the inventory |

## Quick start

```bash
pip install -e ".[dev]"

# A UK company inventory computed entirely with official DESNZ 2025 factors
openscope calculate examples/uk_demo_activities.csv --dataset desnz --gwp AR5 --year 2025 \
    --derive-cat3
```

```text
GHG inventory summary (tCO2e)
────────────────────────────────────────────────────────────
  Scope 1                                        271.186
  Scope 2 (location-based)                       150.458
  Scope 2 (market-based)                          44.252
    (grid-average fallback for: Warehouse)
  Scope 3                                        334.565
    1. Purchased goods and services                0.612
    3. Fuel- and energy-related activities       109.481
    4. Upstream transportation and distribut      52.848
    5. Waste generated in operations              11.452
    6. Business travel                           143.483
    7. Employee commuting                         16.689
────────────────────────────────────────────────────────────
  Total                                          650.004
```

`--derive-cat3` adds **Scope 3 Category 3** (fuel- and energy-related activities) for every
Scope 1 fuel and Scope 2 electricity or heat line: well-to-tank emissions, transmission and
distribution losses, and the upstream emissions of the energy lost. The demo file lists no
Category 3 lines; all 8 are derived, and each trace names the line it came from.

Add `--trace` to see the audit trail for every line:

```text
[S1-GAS]
  Factor DESNZ-2025-1_100_1004_6 — Fuels / Gaseous fuels / Natural gas / Gross CV [UK Government GHG Conversion Factors for Company Reporting 2025 (DESNZ), 2025; reference]
  Edition: 2025, matching the activity year
  CO2: 850,000 × 0.18259 kg/kWh = 155,202 kg × GWP 1 (AR5) = 155,202 kg CO2e
  CH4: 850,000 × 1e-05 kg/kWh = 8.5 kg × GWP 28 (AR5) = 238 kg CO2e
  N2O: 850,000 × 3.39623e-07 kg/kWh = 0.288679 kg × GWP 265 (AR5) = 76.5 kg CO2e
  Energy: 850,000 × 0.902615 kWh/kWh = 767,222 kWh (fossil fuel)
  Total: 155,516 kg CO2e; data quality 3/5 (average_data)
```

The trace names the factor edition each line resolved to, the unit conversion, the GWP
applied per gas and the energy content used by the E1-5 energy mix.

### As a library

```python
from openscope import ActivityRecord, Calculator, Inventory, Scope

calc = Calculator(gwp_set="AR6", reporting_year=2025)
result = calc.calculate(
    ActivityRecord(
        activity_id="boiler",
        quantity=12_000,
        unit="therm",
        scope=Scope.SCOPE_1,
        factor_id="EPA-STAT-NATGAS",
    )
)
print(result.co2e_t, result.trace)

batch = calc.calculate_many(activities)  # errors are collected, not raised
print(Inventory(batch.results).summary())
```

### AI-assisted Scope 3 from your purchase ledger

```bash
pip install -e ".[ai]"            # Claude classifier (needs ANTHROPIC_API_KEY)
openscope classify ledger.csv --out review.csv --llm --factors my_spend_factors.csv
# ... review.csv in a spreadsheet: accept / override / exclude ...
openscope review-apply review.csv --reviewer "Your Name" \
    --activities-out spend.csv --audit-log audit.jsonl --memory suppliers.json
openscope calculate spend.csv --factors my_spend_factors.csv
```

The pipeline runs rules, then supplier memory, then Claude (batched, schema-constrained to your
factor list, prompt-cached), then a confidence gate, then human review. The audit log records
every reviewer decision. Run with `--labels` to measure accuracy, coverage and auto-accept
precision. See [docs/classification.md](docs/classification.md).

### Factor datasets

```bash
openscope datasets                                   # desnz-2024, desnz-2025, desnz-2026,
                                                     # eea-electricity, sample, useeio-1.3
openscope factors --dataset desnz-2026 --search "Hotel stay"
openscope import-desnz ghg-conversion-factors-2026-flat-format.xlsx --out desnz_2026.csv
openscope import-useeio SupplyChainGHGEmissionFactors_v1.3.0_NAICS_byGHG_USD2022.csv \
    --co2e SupplyChainGHGEmissionFactors_v1.3.0_NAICS_CO2e_USD2022.csv --out useeio.csv
openscope import-aib "2025_Final _Residual mix calculation results.xlsx" --out aib_2025.csv
```

**EU grid electricity (EEA), bundled.** `eea-electricity` holds the European Environment
Agency's GHG intensity of electricity generation for the 27 Member States and the EU-27
average, 2015–2025 (g CO2e/kWh, generation-based; 2025 is an EEA early estimate). Use it as
the location-based factor: `EEA-DE` resolves to the year of each activity. The EEA allows
reuse with acknowledgement; refresh it with `openscope import-eea` (see
[`infrastructure/files/factor_importers/eea.py`](src/openscope/infrastructure/files/factor_importers/eea.py) for the JSON source). Pair it with the
AIB residual mix for market-based figures.

**Factor editions matched to the year.** DESNZ publishes a new edition every June, and an
inventory should use the edition for its own year. Write the factor id without the year
(`DESNZ-7_400_4000_5`) and load every edition (`--dataset desnz`; the server does by default):
each activity gets the edition for the year of its period, or the reporting year, and the
trace records which. A year with no edition uses the latest earlier one, with a warning. An id
with a year (`DESNZ-2025-7_400_4000_5`) is used exactly as written. When the comparative year
uses a different edition, the disclosure notes it, because part of the change then comes from
updated factors and methods rather than activity.

**EU electricity (AIB residual and production mixes).** `import-aib` converts the
[AIB European Residual Mixes](https://www.aib-net.org/facts/european-residual-mix) workbook
into per-country Scope 2 factors (34 countries in 2025): the **residual mix** as the
market-based factor for electricity bought without guarantees of origin (`AIB-2025-RM-DE`),
and the **production mix** as the location-based factor (`AIB-2025-PM-DE`). Each factor keeps
its fossil / nuclear / renewable generation mix, so the ESRS E1-5 energy mix fills itself in.
The values are direct CO2 from combustion only (no CH4/N2O, upstream or grid losses). The AIB
data is copyright of the AIB and is not bundled: download the workbook yourself, cite the AIB,
and load the CSV with `--factors aib_2025.csv` (or `OPENSCOPE_FACTOR_FILES` for the server).

**Spend-based factors (US EPA, USEEIO).** `useeio-1.3` holds kg of each gas per 2022 USD
(purchaser price including margins) for 1,016 NAICS-6 commodities. The importer checks every
commodity's per-gas total against EPA's published CO2e: 1,005 match within rounding and can be
recalculated under AR6, and 11 fall back to the published AR5 total.

**DESNZ and GWPs.** DESNZ publishes per-gas values already converted to CO2e with AR5 GWPs.
openscope converts them back to kilograms of each gas, so DESNZ factors can be recalculated
under **AR6**. Factors published only as a CO2e total keep their `gwp_basis` (AR5, or AR4 for
well-to-tank bioenergy), and the trace warns when that differs from your inventory's GWP set.

### Spend-based factors: currency and price year

```bash
openscope calculate spend.csv --fx fx.csv --price-index deflator.csv
```

`fx.csv` holds `year,from,to,rate` and `deflator.csv` holds `currency,year,index`. Get these from
an authoritative source such as a central bank or statistics office; openscope ships no FX or
inflation data. A currency mismatch without FX rates is an error. A price-year mismatch without
an index produces a warning.

### Bring your own factors

```bash
openscope factors --search grid
openscope calculate my_activities.csv --factors desnz_2025.csv --factors supplier_pcfs.csv
```

Factor CSV columns and loading are documented in
[`infrastructure/files/factors.py`](src/openscope/infrastructure/files/factors.py);
lookup and edition selection live in
[`factors/domain/registry.py`](src/openscope/factors/domain/registry.py).
Later files override earlier ones by `factor_id`.

## ⚠️ About the bundled factors

* **`desnz-2024`, `desnz-2025`, `desnz-2026`**: the complete UK Government GHG Conversion
  Factors for Company Reporting (flat files: 2024 v1.1, 2025 v1, 2026 revised July 2026),
  imported unmodified apart from unit and GWP handling.
  Contains public sector information licensed under the
  [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
* **`eea-electricity`**: European Environment Agency, "Greenhouse gas emission intensity of
  electricity generation in Europe" (published 9 November 2026), country level, 2015–2025.
  Re-used under the EEA's reuse policy with acknowledgement of the EEA as the source.
* **`useeio-1.3`**: US EPA Supply Chain GHG Emission Factors v1.3.0 by NAICS-6
  ([DOI 10.23719/1531143](https://doi.org/10.23719/1531143)), US public domain.
* **`sample`** (always loaded unless `--no-bundled`): a few US EPA factors
  (`status=reference`) and **illustrative** placeholders (ids starting `DEMO-`) for demos and
  tests only. The CLI warns when an inventory relies on them.

## Methodology

See [docs/methodology.md](docs/methodology.md).

## Development

```bash
pytest                                    # Python tests (engine, classifier, API)
ruff check . && mypy src                  # lint + strict type-check
cd web && npx ng test --watch=false       # Angular unit tests (Vitest)
cd web && npx ng build && npx playwright test   # end-to-end tests in a real browser
```

The standard end-to-end suite runs against the production build in public-demo mode. It covers the main flows (overview, audit trail, Scope 3 review and export,
pathways, disclosure, factor search), fails on any console error or Content-Security-Policy
violation, checks the demo protections and security headers, runs axe-core accessibility
checks on every page in light and dark mode, and checks that every page fits a phone screen.

## License

MIT © Sabawoon Daqiq (original project; copyright retained).
This fork is maintained at [adamElkasabi/openscope](https://github.com/adamElkasabi/openscope).
Original work: [upstream OpenScope](https://github.com/SabawoonDaqiq8/openscope).

## Financed emissions, XBRL, private workspaces and supplier engagement

The dashboard includes **PCAF**, **XBRL tagging**, **Suppliers** and **Workspace** pages.
PCAF now provides versioned methods for the original seven asset classes: asset-specific
inputs, reported/physical/economic estimation, dated valuation and explicit FX, separate
Scope 3 quality, reconciled exclusions and immutable snapshots. The current standard has
additional unsupported methods/classes, exposed in the coverage report. See
[PCAF methodology and controls](docs/PCAF_METHODOLOGY.md). ESRS export provides version-pinned **partial**
2024 E1-5/E1-6 XBRL tagging with explicit version controls, 35 metric mappings,
supported-subset validation, independent Arelle verification and evidence bundles
(not a complete filing package).
Supplier engagement now includes encrypted quarantined PDF/text uploads, controlled invitation
email delivery, immutable submission/review history, and explicit preview/apply/reverse inventory
allocation. See [supplier operations](docs/SUPPLIER_ENGAGEMENT.md) and
[acceptance evidence](docs/SUPPLIER_VERIFICATION.md).

Authentication, verified email and MFA are **on by default**; public registration is **off**.
Use trusted provisioning and a restricted PostgreSQL role before accepting private data.
See [identity deployment](docs/IDENTITY_DEPLOYMENT.md) and the [coverage audit](docs/audit/AUDIT.md).
**Legacy/demo mode is shared and must not contain confidential data**. The PCAF methodology/valuation/currency increment is delivered with explicit coverage limits.
The supplier and broader inventory-XBRL milestones are delivered with documented limits.
The revised ESRS **entered into force on 10 November 2026**; this implementation still
supports **2024 Set 1 only**, not the revised standards/profile. The September 2026 revised
taxonomy draft, final digital taxonomy and ESEF tagging framework are separate from the
standards' entry into force. Revised-taxonomy support, narrative/target tagging, full
formula completeness and iXBRL/ESEF filing packages remain unsupported; no full-standard
compliance is claimed. See [version and completeness controls](docs/XBRL_CONTROLS.md).
Incomplete energy-source totals and renewable share are withheld rather than tagged as
complete E1-5 facts, independently for current, prior and base periods.

### Coverage and assurance boundary

Implemented controls are not independent accounting assurance or complete regulatory
coverage. XBRL covers 35 application mappings across 20 numeric concepts, with formula
evaluation disabled and `filing_compliant=false`. PCAF supports the original seven of
the pinned standard's ten asset classes, not the entire standard.

Production operation still requires restricted PostgreSQL roles, maintained antivirus,
working email delivery and scheduled workers, encryption-key management, and tested
backups/recovery. MFA and RLS implementation alone do not establish deployment readiness.
Supplier incorporation creates approved **company-level allocated estimates**, not
product-level cradle-to-gate carbon footprints. Independent review must establish
boundaries, allocation suitability, evidence quality and coverage before reliance.

Purchased heat is counted once across Scope 2 reporting methods, independently from
electricity; see [the heat regression and its limits](docs/HEAT_ENERGY_VERIFICATION.md).

See [setup, API contracts, methodology, security and limitations](docs/ENTERPRISE_FEATURES.md)
and the [implementation plan](docs/IMPLEMENTATION_PLAN.md).

### Development import-path migration

Step 13 removes the temporary old root/classification/API compatibility modules;
this is a deliberate breaking development change, not an unchanged 0.15.0 patch
release. The small public `from openscope import Calculator, FactorRegistry` facade
remains. Explicit module CLI/operator entrypoints are now
`python -m openscope.interfaces.cli.main` and
`python -m openscope.interfaces.cli.manage`; ASGI uses
`openscope.interfaces.api.app:app`. See the complete
[owner/import/constructor/pickle and release migration guide](docs/refactoring/STEP13_CLOSURE.md).
Stored accounting/PCAF/supplier snapshots are not reinterpreted to load Python
objects referring to removed modules. Never unpickle untrusted inputs.

### Current development and verification

The feature/test ownership and shared browser harness are complete; no root test
compatibility shims are retained. Start with [the contributor guide](CONTRIBUTING.md)
for supported runtimes and complete acceptance commands. [Verification](docs/VERIFICATION.md)
distinguishes pinned results from current instructions; [the documentation index](docs/README.md)
separates operational guides from historical milestone ledgers.
