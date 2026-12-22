# Broader inventory XBRL — v0.15.0 controls and limitations

**Alpha. Partial voluntary ESRS numeric tagging, not filing-compliant reporting.** This increment broadens the existing inventory exporter, not all ESRS disclosures. It does not transform an incomplete source inventory into a complete sustainability statement.

## Version selection and provenance

`GET /api/xbrl/taxonomies` lists supported/unsupported versions, mappings, units/scales, supported intensity currencies and provenance hashes. Currently **one reviewed profile is supported**:

| Field | Pin |
|---|---|
| API taxonomy ID | `esrs-set1-2024` |
| Mapping version | `inventory-e1-v2` |
| Official namespace | `https://xbrl.efrag.org/taxonomy/esrs/2023-12-22` |
| Entry point | `https://xbrl.efrag.org/taxonomy/esrs/2023-12-22/esrs_all.xsd` |
| EFRAG package | `https://xbrl.efrag.org/downloads/ESRS-Set1-XBRL-Taxonomy.zip` |
| Package SHA-256 | `f9dab98514dbb27b53f6bf94cb1980920e6029d5d21963677954275c217850b3` |
| UTR snapshot SHA-256 | `0236426fa29a1c1bca4b6088f65dc75d01df7c3fa716e5c5ae3f0702d0ba9002` |

EFRAG distinguishes its August 2024 Set 1 taxonomy from the September 2026 revised **draft**. This application does not implement the revised draft, infer legal applicability from reporting year, or fetch arbitrary taxonomy URLs. Explicitly requesting an unsupported ID fails with 422; it never silently falls back. The legacy default remains the original published Set 1 profile for API compatibility, and the dashboard displays the selection.

**Standards applicability is separate from taxonomy support.** The revised ESRS entered
into force on **10 November 2026** under [Delegated Regulation (EU) 2026/1563,
Article 3](https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=OJ%3AL_202601563).
They apply to financial years beginning on or after 1 January 2027; Article 2 provides
2026 transitional choices and requires disclosure of the version used. Calling the
September 2026 *taxonomy* a draft does not mean the revised *standards* are still a
draft or not in force. OpenScope implements neither the revised standards profile nor
the revised taxonomy. Final digital taxonomy availability and the ESEF tagging framework
are separate questions; support for 2024 Set 1 must not be read as coverage of either.

## Energy completeness gate

[Corrective verification](ENERGY_COMPLETENESS_VERIFICATION.md) documents the regression.
Source totals (fossil, nuclear, renewable and renewable purchased energy) and renewable
share are absent when any purchased electricity or heat has an unknown source mix.
Having a mix for only one site or part of one site does not satisfy coverage. Known
fuel components and a complete physical energy total/intensity can remain populated
when only the source split is missing. If energy content is missing, source components,
total, share and intensity are absent too. The known undetermined-MWh diagnostic is
not a complete energy total and has no XBRL mapping.

The gate runs separately on current, prior and base inventories before formatting or
tagging. Warnings identify the affected year; they do not stand in for the gate. Null
facts are omitted by the exporter, while supported complete facts (including genuine
zero values and unaffected periods) remain exportable. This does not certify inventory
coverage, self-generated non-fuel renewables, or filing completeness.


Each taxonomy/mapping change requires a reviewed profile/version update, official concept/type/period/dimension evidence, independent validation and new tests. Source hashes for the official core schema and E1-5/E1-6 definition linkbases are recorded in the independent report (local artifact: `audit/xbrl_external_validation.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)). No fabricated extension concepts are used to disguise missing mappings.

## Coverage: 35 source-metric mappings, not 35 separate taxonomy concepts

The registry currently maps **35 possible application metric keys to 20 distinct numeric concepts**, with category dimensions distinguishing fifteen Scope 3 breakdowns. A given inventory may populate far fewer. Mapped-row counts are not a percentage of the ESRS taxonomy, requirements, material disclosures, or legal filing completeness.

| Application rows | Mapping boundary |
|---|---|
| `scope1`, `scope2_location`, `scope2_market`, `scope3` | Original four gross emissions concepts |
| `total_location`, `total_market` | Official `LocationBasedGreenhouseGasEmissions` / `MarketBasedGreenhouseGasEmissions`, keeping the Scope 2 bases separate |
| `scope3_cat_1` … `scope3_cat_15` | `GrossScope3GreenhouseGasEmissions` with `Scope3GHGEmissionsCategoryGHGProtocolAxis` and the reviewed category member |
| `scope1_ets` | Share of Scope 1 emissions from regulated trading schemes; source percentage divided by 100 |
| `biogenic_scope1/2/3` | Official scope-specific biogenic CO2 concepts, outside gross scopes |
| `energy_fossil`, `energy_nuclear`, `energy_renewable` | Source-specific energy consumption in MWh |
| `energy_renewable_fuels`, `energy_renewable_purchased`, `energy_self_generated` | Available renewable fuel/purchased/self-generated components |
| `energy_total` | Energy consumption related to own operations, in MWh |
| `energy_renewable_share` | Pure fraction: display percentage divided by 100 |
| `intensity_location`, `intensity_market` | Total GHG emissions per currency unit of net revenue; source values per million divided by one million |

Deliberately **unmapped**:

- Aggregate `biogenic`: scope-specific facts are used instead of inventing a combined biogenic concept.
- `energy_fossil_fuels`: the combined own-combustion row does not establish the taxonomy's fuel-type breakdown.
- `energy_undetermined`: unknown electricity mix is not silently declared fossil, renewable or nuclear.
- `energy_intensity`: the inventory does not establish a high-climate-impact-sector-specific revenue boundary. A label alone cannot establish it.
- E1-4 targets, narrative/text blocks, transition plans, removals, credits, policies, other environmental/social/governance disclosures and extensions are not part of this inventory-row exporter.

Every unknown source row gets an explicit unmapped reason. Mapped-but-unpopulated rows appear in `missing_data`; `populated_periods` distinguishes current/prior/base availability. No missing value becomes an XML zero or nil assertion. A supplied zero is emitted. Category values reflect inventory contents, not a determination that all fifteen categories have been assessed for significance or completeness.

## Units, periods and accounting controls

- Gross emissions use `utr:tCO2e`. Biogenic rows contain CO2 only (GWP = 1); the official concepts use `ghgEmissionsItemType`, so the XBRL UTR unit is `tCO2e` with unchanged numeric tonnes. Coverage metadata records the source `tCO2` and the explanation.
- Energy uses `utr:MWh`; percentages use `xbrli:pure`. Thus 25% becomes `0.250000`, not 25.
- Revenue intensity uses an XBRL divided unit: numerator `utr:tCO2e`, denominator `iso4217:EUR` (or another explicitly supported currency). A source 240 tCO2e per million EUR becomes `0.000240000` tCO2e/EUR. No exchange conversion is performed. A populated intensity without a supported uppercase ISO currency, or with a mismatched source unit, blocks export. The catalog currently allows 25 reviewed currency codes rather than pretending to validate every possible code.
- Current revenue/ETS inputs are optional. The HTTP inventory service does not infer historic revenue or copy current intensity into prior/base periods. Missing comparative intensity stays omitted.
- Calendar-year duration contexts only. Prior year must precede current; base may equal but cannot follow current. No fiscal/non-calendar reporting support is implied.
- Base facts explicitly use `CurrentlyStatedBaselineMilestonesOrTargetYearsAxis=BaselineYearMember`. Prior and base sharing a year retain distinct meanings; equal values do not erase the baseline fact. Conflicting source values for the same metric/year are rejected because this profile has no restatement-selection workflow.
- Category contexts carry the appropriate category member in `scenario`; base/category contexts carry both dimensions. Category rows appearing only in the base inventory are preserved.
- Accuracy is 3 decimals for physical quantities, 6 for pure fractions and 9 for intensity. Decimal conversion is explicit; XML escaping is handled by the XML library. Duplicate identical fact aspects are suppressed; conflicting aspects/duplicate source keys are rejected.
- Gross/nonnegative finite values and source-unit compatibility are checked. When all component rows are supplied, each period's location/market total must reconcile to Scope 1 + that Scope 2 basis + Scope 3, within source rounding tolerance. The source disclosure's blocking readiness checks also block export. Warnings remain visible, not silently promoted to assurance.

## API and dashboard

All inventory routes are authenticated and tenant-scoped, including both comparative IDs. The exporter never resolves a foreign inventory by bypassing the existing service. Viewer access follows existing read permissions; no new unauthenticated file-upload or validation endpoint was added.

| Route | Output |
|---|---|
| `GET /api/xbrl/taxonomies` | Allowlisted profiles, mappings and provenance |
| `GET /api/inventories/{id}/disclosure/tagging` | Coverage and limitations |
| `GET /api/inventories/{id}/disclosure/xbrl/validation` | Supported-subset validation result, warnings and instance SHA-256 |
| `GET /api/inventories/{id}/disclosure/xbrl` | Freshly validated instance XML |
| `GET /api/inventories/{id}/disclosure/xbrl/bundle` | Review evidence ZIP |

Shared query options: `taxonomy_id`, `entity_identifier`, `entity_scheme`, `prior_id`, `base_id`, `net_revenue`, `revenue_currency`, `ets_share` (fraction 0–1). Exports require a nonblank entity identifier and HTTP(S) identifier scheme; the scheme is an identifier namespace, **not fetched**. Unknown options/invalid numbers are rejected. Coverage can be inspected before the entity is supplied. Validation errors return `valid: false`; unsupported profiles/invalid query fields return 422. Direct XML/ZIP export also revalidates and returns 422 on failure, independently of browser state.

The dashboard provides labelled fields for these options, reviewed mapping details, dimensions, source/export units and scales, unsupported/missing data, validation results and download controls. **Validate supported subset** before download. Editing any option invalidates the displayed result for download purposes; late responses for obsolete inputs are ignored. The XML SHA-256 connects the validation report to the exact instance. Fresh server-side validation prevents a forged/stale UI state from bypassing checks.

The evidence bundle contains:

- `instance.xbrl`
- `source-disclosure.json` (source values, periods, checks and basis)
- `coverage.json`
- `validation.json`
- `taxonomy-manifest.json`

The instance digest is reproducible for unchanged source/options. ZIP container timestamps may differ. No export archive is automatically persisted or signed in the database, and this does not replace an organization's approval/retention policy. Downloads contain sensitive entity/inventory data: store and share them privately.

## Two validation layers — never conflate them

### Built-in request validation

Every export runs input/readiness checks and a bounded, network-free structural validator for the **generated supported subset**. It checks the selected entry point, namespace bindings, duration contexts, units, known concept/dimension combinations, references, nonnegative finite facts, percentage range, accuracy and duplicate aspects. Oversized XML, entity/DOCTYPE declarations and malformed XML are rejected by the library helper. The HTTP API generates XML from authorized inventories; it does not accept arbitrary customer XML or remote schemas.

The response states `scope=generated-supported-subset`, `independent_processor=not_run_in_request`, `formula_completeness=not_evaluated` and `filing_compliant=false`. `valid=true` means these subset checks passed, not official DTS/formula/filing validation. The helper is not a general-purpose XBRL validator for arbitrary third-party reports.

### Independent processor gate

`scripts/verify_xbrl.py` checks the package hash, verifies every mapping's official concrete type and duration period and its dimension/member symbols, generates the 35-row/105-fact synthetic fixture, and invokes **Arelle 2.48.1** against the actual official taxonomy with XBRL Schema/Dimensions/UTR validation. Both the positive and deliberately broken-unit instances are then checked **offline**. Arelle's process exit code alone is not treated as success: the script reads structured errors/warnings and requires a completed validation.

**Formula evaluation is disabled (`--formula none`)**. The fixture is not all mandatory/material disclosures; no claim of full ESRS formula satisfaction or legal filing conformance is made. This gate is not run on every API export and is not a statement that every customer report has been independently reviewed.

## Reproduce independent validation

Install the optional processor in a controlled environment:

```sh
pip install -e '.[xbrl-validation]'
```

Obtain a reviewed local UTR XML snapshot from `https://www.xbrl.org/utr/utr.xml`; the script enforces the hash above. Then:

```sh
python scripts/verify_xbrl.py \
  --package .cache/xbrl/ESRS-Set1-XBRL-Taxonomy.zip --download-package \
  --arelle-cache .cache/xbrl/arelle-cache --utr .cache/xbrl/utr.xml \
  --prepare-online --output .cache/xbrl/verification.json
```

`--download-package` fetches only the fixed EFRAG package URL and verifies its hash before use. `--prepare-online` explicitly lets Arelle populate its cache with standard taxonomy dependencies; omit it on a pre-provisioned cache for offline operation. The final positive/negative gate always uses offline mode and fails if dependencies are missing. External schemas must be maintained in the operator's cache; the core application/wheel does not bundle the entire DTS, Arelle or a prewarmed cache. No hidden network provisioning occurs during API requests. The package and UTR are pinned; transitive external DTS resources are resolved by Arelle from their referenced locations/cache, not claimed to be a fully vendored hermetic toolchain.

The new CI job performs the same controlled online preparation followed by offline gates and uploads its validation report. A local successful run does **not** mean that this new job has already run on the hosted repository. The existing supplier CI evidence in its historical document is for that older published commit only.

For an actual exported instance, an operator can run Arelle separately with the reviewed package/cache and `--workOffline --validate --utr --formula none`; assess formula/disclosure/filing requirements separately. Keep customer XML and logs out of public CI artifacts.

## References

- [EFRAG taxonomy project and version distinction](https://www.efrag.org/en/projects/esrs-xbrl-taxonomy/exposure-draft-consultation)
- [Official Set 1 package](https://xbrl.efrag.org/downloads/ESRS-Set1-XBRL-Taxonomy.zip), particularly `common/esrs_cor.xsd` and `def_esrs_301050.xml` / `def_esrs_301060.xml`
- [XBRL Unit Type Registry](https://www.xbrl.org/utr/utr.xml)
- [Acceptance plan](XBRL_PLAN.md) and [recorded verification](XBRL_VERIFICATION.md)
