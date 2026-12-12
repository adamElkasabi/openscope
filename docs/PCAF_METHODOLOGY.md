# PCAF milestone — versioned methods, valuation, FX and coverage

## Scope and standard pin

This is the next milestone after `e9bd939` (audit + identity/isolation). Supplier engagement
and broader XBRL are **not** included in this increment and remain next, in that order.

The implementation is pinned to **PCAF Part A, Third Edition (December 2025)**, official
PDF revision `PCAF-PartA-2025-V3-15012026.pdf`:

- Official standard landing page: https://carbonaccountingfinancials.com/standard
- Document: https://carbonaccountingfinancials.com/files/standard-launch-2025/PCAF-PartA-2025-V3-15012026.pdf
- Downloaded PDF SHA-256: `7c2b6b9725df9723e2837a42faf96cb5af8d821a7936b401d6ca58fbcc394a2c`.
- Machine identifier: `PCAF-PartA-2025-third-edition-2026-01-15`.

The official document was downloaded and its relevant method/quality tables reviewed before
implementation. The document is not bundled or republished. No PCAF factors, FX rates or
proprietary datasets are silently downloaded. The 36 shipped templates are **synthetic**,
not official PCAF worked examples, production factors, assurance or licensed data feeds.

**This milestone completes the specified engineering controls and broader estimation support
for the original seven asset classes. It is not complete support for every method or all ten
asset classes in the current standard.** Coverage below is deliberately explicit. Unsupported
methods fail input validation; unsupported positions can be disclosed as exclusions with a
balance and reason, never silently calculated using another asset class.

## Versioning and compatibility

`openscope.pcaf_v2.Portfolio` requires `schema_version: 2` and the exact edition identifier.
The existing `/api/pcaf/calculate` and `/api/pcaf/portfolios` accept this model alongside the
old unversioned model. The models forbid extra fields; a malformed v2 payload cannot fall
back to legacy acceptance. `/api/pcaf/methodology` returns the matrix/pin and
`/api/pcaf/templates` returns the synthetic templates. All use normal authentication/roles.

Saved snapshots store the validated, normalized input (including defaults), all original
sources, method inputs, dates/currencies/FX, and the result. There is no update/delete route
for portfolio snapshots. Old snapshots remain unchanged and viewable; they are **not**
automatically upgraded by inventing missing currency/date/evidence fields. New legacy
calculations are marked `schema_version: 1`, `calculation_complete: false`, with an explicit
migration warning. The dashboard allows new calculations only with version 2.

The original legacy formula capped ratios at one, including property/vehicle ratios. The
versioned implementation **does not apply an unsupported universal cap**: ratios above one
remain visible, generate a review issue and make `calculation_complete` false. The older
snapshot's arithmetic is not silently rewritten. Any restatement requires a new reviewed v2
snapshot. Unknown vehicle origination value is a distinct standard-defined 100% fallback,
not a universal cap.

## Financial and valuation controls

Every included position carries an ID, name, outstanding money snapshot, origination date,
asset-specific record, valuation (or an explicitly allowed missing-valuation reason),
emissions year, explicit annual emissions-period start/end, and methodology inputs. Every
monetary snapshot has an amount, currency, actual date and source. Non-finite/negative values and nonpositive denominators fail.

| Asset | Required financial basis / controls | Reference |
|---|---|---|
| Listed equity / corporate bonds | Listed issuer: EVIC from common/preferred market capitalization, debt and minority interests. No cash deduction field. Private corporate bond: total equity + debt or sourced total-assets fallback. Instrument/listing combinations validated. | §5.1, pp.42–44; fn.42/44 |
| Business loans / unlisted equity | Listed business borrower: EVIC, **not** generic book equity + debt. Private borrower: equity + debt or explained total-assets fallback. Negative equity set to zero; equity investments in negative-equity companies receive zero attribution. | §5.2, pp.57–59 |
| Project finance | Project-specific ID/sector/country; project equity + debt, explained total-assets fallback, or project value at origination for missing standalone balance sheet. | §5.3, pp.67–71 |
| CRE / mortgages | Property ID/type/country; original property value and its **origination date**, or latest-available value frozen from the original accounting date with an explicit fallback reason. | §5.4–5.5, pp.78–86 |
| Vehicle loans | Vehicle/fleet ID/country, type/make-model when required; vehicle value at origination. If unavailable, an explained 100% attribution fallback; repaid balances yield zero. | §5.6, pp.91–93 |
| Sovereign debt | ISO-style three-letter country ID, stated GDP year, PPP-adjusted GDP in international USD and explicit territorial-production boundary excluding LULUCF. GDP date/year must agree. | §5.9, pp.140–145 |

Outstanding balances must be at the exact portfolio reporting date. Origination cannot be
later. Valuation cannot be future-dated. Origination-based values must retain their original
dates, not be forced to the reporting date. Older company financial valuations and older
emissions/factor vintages are visible warnings: the standard allows most-recent appropriate
available data, not fabricated same-year data. Annual emissions periods must contain 365/366 days, end in the declared emissions year
and not end after reporting. Other period lengths (including 53-week financial years)
are not supported. Revenue must correspond to the emissions year and not be future-dated.
Scope 3 inputs share the exposure's declared emissions period.

EVIC / book equity + debt are derived from explicit components, not a contradictory free
parallel total. Fallbacks require explanations. The selected country/sector must match
economic factors; building statistics must match property type/country. Physical factor
units must match activity units exactly. No guessed tonne/kg, litre/m³ or currency conversion.

### Frozen property fallback: persistence and concurrency

The API saves the first fallback baseline in `pcaf_valuation_locks`, keyed by tenant and
country/property ID/origination date. Later calculations and saves reject changed amount,
currency, valuation date, first accounting date or a switch away from the frozen basis with
HTTP 409. Sources can be annotated differently without changing the numerical baseline.
Dry calculation does not establish a baseline; saving does. Competing first saves serialize
through a unique database key, so conflicting baselines cannot both be committed.

The ledger is immutable through normal ORM sessions; PostgreSQL adds restrictive UPDATE
and DELETE deny policies as well as forced tenant RLS. This is now the **tenth** tenant-data
table. PostgreSQL runtime startup requires its RLS installation. As with all RLS, this does
not defend against database administrators or arbitrary application-code compromise.

Stable property IDs and correct origination dates are a caller responsibility: changing an
asset's identity creates a new key, not a fuzzy match. Legacy snapshots have no inferred
baseline. Original valuation evidence still needs human review. Standalone library calls
validate one snapshot only; cross-snapshot controls require the API's tenant database.

### FX policy

The portfolio chooses a recognized ISO 4217 monetary currency. Each used non-base currency
requires exactly one positive, bounded, sourced rate dated **exactly the reporting date**,
expressed as `portfolio_currency_per_unit`. Duplicate, unknown, stale, extra, zero or missing
rates fail validation. The base currency has implicit rate 1 and cannot have a second rate.

All money is normalized through that explicit snapshot. Revenue and its sector factor can
have different currencies, with a traced cross-rate via the portfolio currency. Original
valuation dates and source amounts are preserved; applying reporting-date FX does not turn
an origination valuation into a new appraisal. This is the implementation's explicit
current-FX policy, not a claim that PCAF mandates one universal FX convention. No rate is
inferred from a currency name or fetched from the network. Source authenticity and choice
of suitable official rates remain the reporting institution's responsibility.

For sovereigns, GDP is explicitly PPP-adjusted international USD; it is **not** ordinary
nominal GDP converted at market FX. The input's PPP value must come from its stated source.
Market FX can normalize the nominal loan currency to USD; the engine does not manufacture
a purchasing-power adjustment.

## Supported methods and derived quality

Quality describes the submitted evidence/method; it does not certify that a claim or source
was independently verified. `verified: true` requires an assurance reference. Free numeric
quality-score overrides are not accepted in v2. Scope 3 evidence and quality are separate.

| Asset class | Method / inputs | Quality score | Source table |
|---|---|---|---|
| Listed / business / project | Reported Scope 1/2, verified/unverified | 1 / 2 | 5.1-2 / 5.2-1 / 5.3-1 |
| Same | Primary energy quantities × unit-specific factors + explicitly stated additional process Scope 1 | 2 | Options 2a |
| Same | Primary production quantities × production factors | 3 | Options 2b |
| Same | Annual revenue × country/sector revenue intensities, then attribution | 4 | Options 3a |
| Same | Outstanding × sector asset intensity when denominator is unavailable | 5 | Options 3b |
| Same | Outstanding × sector asset-turnover × revenue intensity when denominator is unavailable | 5 | Options 3c |
| CRE / mortgages | Metered energy × supplier-specific / average factors | 1 / 2 | 5.4-1 / 5.5-1, 1a/1b |
| Same | Floor area × official-label annual kWh/m² × energy-mix intensity | 3 | 2a |
| Same | Floor area × country/property-type statistical kWh/m² × intensity | 4 | 2b |
| Same | Average building annual kWh × energy-mix intensity | 5 | 3 |
| Vehicles | Actual annual fuel/electricity × fuel/grid factors | 1 | 5.6-1, 1a |
| Same | Actual distance × known make/model efficiency × factors | 1 | 1b |
| Same | Local / regional statistical distance × known make/model efficiency | 2 / 3 | 2a/2b |
| Same | Statistical distance × vehicle-type / average-vehicle efficiency | 4 / 5 | 3a/3b |
| Sovereign | Reported territorial emissions, verified/unverified | 1 / 2 | 5.9-6, 1a/1b |

Physical inputs state quantity, unit, matching factor unit, factor year/source, activity
source and geography. Inputs cover annual asset emissions before attribution, **not** an
already-financed share. Corporate physical methods require a boundary note and explicit
process emissions (including an attested zero); they are not a general process-inventory
reconstruction engine. Scope 1/2 are returned separately.

Building area methods use whole-building annual kWh with **source-weighted** Scope 1 and
Scope 2 kgCO₂e/kWh intensities. These must reflect the fuel/electricity mix; applying both
unweighted full-fuel and full-grid factors would be incorrect source data. The metered
method instead accepts separate fuel/electricity activities. Statistical geography and
property type must match the building; label estimation requires label and evidence.

Vehicle distance methods explicitly state litres/100 km and kWh/100 km separately, so
hybrids do not merge incompatible units. Unit conversion is `/100` for distance and `/1000`
for kg→tonnes. Make/model or type must be identified when its efficiency basis requires it.
A single vehicle record may represent a fleet only if the supplied annual quantities and
origination value refer to the same entire fleet boundary.

For corporate/project Scope 3, supported methods are reported totals (quality 1/2) and
sourced revenue-sector estimation (quality 4). Energy-only estimation cannot claim to
cover Scope 3. Direct asset/turnover methods have no invented denominator or attribution
ratio (`null`); Scope 3 for those direct methods is explicitly unsupported and rejected.

## Coverage, disclosures and completeness flags

The full financial perimeter is mandatory:

- `total_portfolio_outstanding` is declared in portfolio currency.
- Included **plus excluded** normalized balances must reconcile to it (up to an explicit
  rounding tolerance: max 0.01 portfolio-currency units or relative 1e-12).
- Unsupported/missing-data positions must carry a balance, class and nonblank reason.
- Exposure coverage = included / all recorded balances, not included / included.
- Scope 3 coverage = balances with known Scope 3 / all balances. Known zero is distinct
  from missing; missing is `null` at line level, never fabricated measured zero.
- Scope 1/2 quality is weighted over included balances; Scope 3 quality is weighted
  **separately over known Scope 3 balances**. Zero-balance denominators yield `null`, not NaN.
- Results disclose per-asset-class totals, quality and coverage, exclusions, method/pin,
  original-input snapshots, normalized amounts, financial basis and warnings/traces.
- The declared total and rounding reconciliation difference are retained. Coverage uses the
  actual reconciled line sum, preventing over-100% coverage or negative exclusions from
  tolerated cent-level rounding.

The reporting perimeter also records operational/financial consolidation control, boundary
description, base-year recalculation policy and significance threshold. These are recorded
attestations, not independently verified legal reporting decisions. The application cannot
detect an institution omitting an asset from **both** its declared total and submitted rows:
reconciliation to the general ledger remains an external control.

`calculation_complete` means no currently detected supported-calculation/coverage issues;
it is false for excluded positions, missing corporate/project Scope 3, missing sovereign
including-LULUCF disclosure, above-one attribution or no positive included exposure.
Warnings about stale data remain visible. This flag is **not** full PCAF disclosure readiness
or legal filing compliance. `filing_compliant` is always false.

### Sovereigns remain separate

Core Scope 1 is territorial production excluding LULUCF. Optional separately sourced net
LULUCF allows an additional **including-LULUCF** figure, required to clear the corresponding
issue. Consumption emissions are a separately sourced supplemental figure, not added to
production totals. Imported energy Scope 2 and imported non-energy Scope 3 use the explicit
sovereign scope definitions, not company operational boundaries. Only reported sovereign
figures are supported; corporate revenue proxies for sovereign Scope 3 are rejected.

Sovereign, corporate and other classes overlap. Results retain per-class totals and warn of
this overlap; the all-known-scopes sum is an arithmetic portfolio figure, not a claim of
mutually exclusive global emissions or permission to net LULUCF against corporate emissions.

## Explicit exclusions from implementation

The current standard has ten asset classes. The following are represented in the exclusion
perimeter but **not calculated**: use-of-proceeds structures, securitizations/structured
products and sub-sovereign debt. Unsupported additional methods include sovereign physical
and economic estimates, physical Scope 3 estimates, direct-proxy Scope 3, embodied vehicle /
construction emissions, automated proxy matching, optional undrawn commitments, inflation
adjustments and inventory-fluctuation analysis. Not all industry-specific disclosure rules,
financial instrument accounting treatments or validation of third-party assurance are modeled.
No certification or full current-standard compliance is claimed.

## Dashboard and API operation

The `/pcaf` page offers a class/method template selector and structured JSON editor exposing
all fields rather than hiding asset-specific inputs behind a generic denominator label.
Calculate validates without saving. Calculate & save creates a snapshot. Results display
coverage issues, separate qualities, exclusions, per-class totals and line traces. JSON
download binds the result to the **submitted snapshot**, not subsequent editor changes.
Legacy snapshots display a prominent warning and require manual explicit reconstruction
before any new version 2 calculation. Automatic migration is intentionally absent.

Start with `examples/pcaf_v2_portfolio.json`. For example, authenticated requests can POST
it unchanged to `/api/pcaf/calculate`, or `/api/pcaf/portfolios` to persist. It is synthetic;
replace it before any real reporting.

## Deployment and verification

Run the existing controlled migration as database owner, then grant the restricted runtime
role DML on the newly created table as documented in `IDENTITY_DEPLOYMENT.md`. Do not bypass
startup RLS checks or serve as the migration owner. Existing PostgreSQL deployments must
migrate before this code starts; SQLite creates the additive ledger table automatically.

Reference evidence: `tests/reference/pcaf_v2_cases.json`, `tests/test_pcaf_v2.py`,
`tests/test_pcaf_v2_api.py`, PostgreSQL concurrency/isolation and browser tests. All 36
class/method templates have independent hand-derived expected numeric results; rejection
cases cover currency, valuation/date, units, provenance, disclosure and coverage boundaries.
See `PCAF_VERIFICATION.md` for executed results and commands. This is engineering evidence,
not independent external assurance of factor values, FX sources or an institution's accounts.
