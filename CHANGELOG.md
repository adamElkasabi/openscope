# Changelog

## Unreleased — assurance pack, slice 1

### Added
- **Closed reporting periods with restatements and an auditor role.**
  `POST /api/periods/{year}/lock` (administrators only, once per year),
  `GET /api/periods` (any authenticated read role) and an optional
  `restatement_reason` on `POST /api/inventories`. Deleting an inventory in a closed year
  returns 409, and creating one there requires a stated reason that is recorded against the
  inventory it supersedes. Locks and restatements are append-only, guarded in the ORM
  session, by PostgreSQL restrictive policies, and by the absence of any update/delete use
  case. The role vocabulary gains `auditor`, which is read-only like `viewer`. See
  [docs/ASSURANCE_PACK.md](docs/ASSURANCE_PACK.md) and
  [docs/COMPETITIVE_GAPS.md](docs/COMPETITIVE_GAPS.md).

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- **HEAD requests are answered from the GET handler**, with the same status, headers and
  content length but no body. Uptime probes and CDN health checks that use HEAD no longer
  receive 405 on `/`, `/api/health`, `/api/meta` or any other read endpoint. Routing,
  authentication, readiness gates and method-not-allowed responses behave exactly as they
  do for GET.
- Runtime and development dependencies declare compatible major upper bounds
  (`pydantic>=2.6,<3`, `fastapi>=0.115,<1`, `sqlalchemy>=2.0,<3`, `psycopg>=3.2,<4`,
  `pytest>=8,<10`, `mypy>=1.10,<3` and so on), so a new major release cannot silently
  change an accepted environment. `cryptography` keeps its upstream lower-bound-only
  guidance and `arelle-release` stays pinned to 2.48.1.
- The frontend lockfile moves `css-what` to 8.1.0, `domutils` to 4.1.2 and their
  transitive `entities` to 9.0.0, clearing the two development-only advisories recorded
  for Step 15. Production dependencies were already unaffected.

## 0.15.0 — inventory XBRL and final refinement

### Added
- **Broader inventory XBRL tagging** (partial voluntary ESRS coverage, not a filing
  package): `GET /api/xbrl/taxonomies` exposes one reviewed `esrs-set1-2024` profile with
  pinned package/UTR SHA-256 hashes and rejects unsupported ids with 422 instead of
  falling back. 35 metric mappings across 20 numeric concepts cover E1-5/E1-6 figures,
  all 15 Scope 3 category dimensions, base/prior facts, percentages as pure fractions and
  per-currency intensity units.
- Per-inventory tagging endpoints: `GET /api/inventories/{id}/disclosure/tagging` (mapped,
  populated and unmapped source-row coverage), `…/disclosure/xbrl` (download gated on
  disclosure readiness blockers), `…/disclosure/xbrl/validation` (supported-subset
  validation) and `…/disclosure/xbrl/bundle` (instance, disclosure, coverage, validation
  and taxonomy manifest).
- Energy completeness gate: source totals and the renewable share are withheld rather than
  tagged as complete E1-5 facts when any purchased electricity or heat has an unknown
  source mix, independently per period.
- Independent Arelle 2.48.1 validation gate in CI: the positive fixture must produce no
  errors or warnings and the negative fixture must be rejected, using the pinned taxonomy
  and UTR snapshot.

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- The container image installs the `postgres` extra, so
  `OPENSCOPE_DB_URL=postgresql+psycopg://…` works in the published image instead of
  requiring a custom rebuild (see [identity deployment](docs/IDENTITY_DEPLOYMENT.md)).
- Included the PEP 561 `py.typed` marker so installed consumers can use the existing
  inline annotations, not only source-checkout type checks.
- Made verification and OpenAPI export commands import-safe, with explicit command
  entry points and UTF-8 report output; OpenAPI export now has standard CLI help.
- Simplified frontend lint globs to cover all existing and future feature directories
  without narrowing current coverage.
- Added a documentation index, current verification guide and offline local-link
  check in CI; marked older milestone results as history rather than current proof.
- Pointed both dashboard source links at this fork while retaining upstream attribution.
- Corrected moved source links, retired browser/test commands and outdated deployment
  language. No accounting methods, public API contracts or security policies changed.


## 0.14.0 — supplier evidence, delivery and controlled incorporation

### Added
- **Private supplier evidence collection.** PDF (signature/end-marker) or printable UTF-8
  text uploads of 1 B–5 MiB with a bounded multipart body, stored quarantined and served
  only as attachments. A scanner worker (`manage scan-evidence`) fails closed: exit 0 is
  clean, 1 rejected, anything else stays unavailable, with three attempts, a five-minute
  lease and a 45-second timeout and no shell invocation.
- **Controlled invitations.** Capability links are stored hashed server-side and resolve a
  single request and workspace; delivery is either a manual private link or a queued email
  through the encrypted outbox (`manage deliver-mail`, bounded retries, 60-second backoff).
  Rotation, revocation, expiry and cancellation invalidate the previous capability.
- **Immutable submission and review history** with accept/request-changes reviews, stale
  reviews rejected with 409, and prior revisions retained.
- **Previewed, reversible inventory incorporation.** `…/incorporation/preview`,
  `…/incorporation` and `…/incorporation/reverse` create a new inventory snapshot with
  explicit replaced activity ids and lineage; apply requires an unchanged preview, and
  stale heads, duplicate incorporation and duplicate reversal are rejected.
- Five append-only tenant tables (`supplier_events`, `supplier_evidence`,
  `supplier_quotas`, `supplier_inventory_states`, `supplier_inventory_links`) covered by
  forced restrictive RLS, plus the `/api/supplier-requests` and `/api/supplier-portal`
  endpoint families.

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- The supplier migration is additive and transcribes surviving submissions once as
  `legacy-import`; there is no destructive down-migration and past overwritten revisions
  are not reconstructed.
- Supplier data is company-level allocated evidence only, not product-level
  cradle-to-gate factors; see [supplier operations](docs/SUPPLIER_ENGAGEMENT.md) and
  [verification](docs/SUPPLIER_VERIFICATION.md).


## 0.13.0
### Added
- **EU location-based electricity factors** from the EEA indicator "Greenhouse gas emission
  intensity of electricity generation": `eea-electricity`, 27 Member States and the EU-27
  average, 2015–2025 (308 factors; 2025 is an EEA early estimate). `EEA-DE` resolves to the
  activity's year like the DESNZ editions. Loaded by the server by default.
- `openscope import-eea` to refresh it from the EEA website's content API

## 0.12.0
### Added
- **DESNZ 2026** conversion factors (revised flat file of 31 July 2026) and **DESNZ 2024**,
  alongside 2025: `desnz-2024`, `desnz-2025`, `desnz-2026`, and `desnz` for all three
- **Factors matched to the activity year**: an id without its year (`DESNZ-7_400_4000_5`)
  resolves to the edition for the activity's period or the reporting year, falling back to
  the latest earlier edition with a warning; the trace records the edition
- Readiness check `factor-editions` when the comparative year uses different factor editions
- A test that every DESNZ id keeps its unit and scope across editions

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- The server loads all three DESNZ editions by default
- The demo files use year-free ids, so the 2024 comparatives now use 2024 factors (2024
  total 904.2 t instead of 795.2 t); derived Category 3 lines follow the same edition, and a
  manual Category 3 line with a year-free id still prevents double counting
- The case study, README screenshots and copy describe the year-matched comparatives

## 0.11.0
### Added
- **ESRS E1-4 GHG emission reduction targets** from pathway scenarios (`openscope.targets`):
  base year and value, target values for 2030 and every 5 years after, reduction against the
  base year, scope shares of the combined Scope 1+2 target, gases covered, comparison with the
  SBTi near-term minimum rates, and lever contributions by boundary (§34(a)-(f))
- Readiness checks: missing 2030 value, base year mismatch, near-term horizon, ambition below
  the SBTi minimum, missing Scope 3 target, shortfall against the target, illustrative levers
- Pathway page: E1-4 panel with Markdown, CSV and JSON downloads; `PathwayOut.e1_4`;
  `POST /api/inventories/{id}/pathway/e1-4?format=`; CLI `openscope pathway --e1-4 md|csv|json`
- Pathway results carry per-boundary trajectories and lever contributions

### Fixed
- `openscope pathway` gave levers the descriptions of derived Category 3 lines, so a lever
  selecting "natural gas" also reaches the gas well-to-tank line, as it does in the dashboard

## 0.10.0
### Added
- **Scope 3 Category 3 derived from Scope 1 and 2**: well-to-tank emissions of fuels,
  electricity and heat, transmission and distribution losses and their upstream emissions,
  one traced line per upstream factor (`--derive-cat3`, `derive_cat3` on upload, a dashboard
  option, on by default there)
- Factors can link their upstream factors (`cat3_factor_ids`); the DESNZ importer links 552
  of the 2025 factors from their IDs
- Purchased electricity is counted once per site; upstream factors already used by a
  Category 3 line are not derived again
- Readiness checks: derived Category 3 lines (info), Scope 1/2 energy without Category 3
  (warning); the line explorer marks derived lines

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- The demo inventories derive Category 3 instead of listing it by hand; the 2025 demo now
  also includes the upstream emissions of electricity lost in the grid (the 2025 total stays
  at 650 t)

## 0.9.0
### Added
- **EU electricity factors from the AIB European Residual Mixes**: `openscope import-aib`
  converts the AIB workbook into per-country Scope 2 factors, the residual mix
  (market-based, `AIB-<year>-RM-<country>`) and the production mix (location-based,
  `AIB-<year>-PM-<country>`). The 2025 workbook gives 65 factors for 34 countries. The AIB
  data is not bundled: it is copyright of the AIB.
- Factors can carry their generation mix (`fossil_share`, `nuclear_share`,
  `renewable_share`), shown in the calculation trace
- ESRS E1-5 splits electricity without certificates automatically: the market-based factor's
  mix first, then a stated mix, then the location-based factor's mix. The readiness checks say
  which basis covered how many MWh.

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- The `energy-mix` warning is raised only for electricity no mix covers

## 0.8.0
### Added
- **ESRS E1-5 energy consumption and mix**: fossil (§37(a)), nuclear (§37(b)) and renewable
  (§37(c)(i)-(iii)) energy in MWh, total, renewable share and energy intensity, in the ESRS
  disclosure, API, CLI (`--grid-mix`) and dashboard (grid-mix inputs, section headings)
- **Biogenic CO2** reported outside the scopes, by scope, in the ESRS table
- Factors carry `energy_kwh_per_unit`, `energy_source` and `biogenic_co2_kg`; results carry
  `energy_kwh` and `biogenic_co2_kg`, with audit-trail lines
- DESNZ importer derives net calorific values from the dataset (157 factors) and links
  outside-of-scopes biogenic CO2 to in-scope factors when the match is unambiguous (54)
- `openscope.energy` module: electricity counted once per site, certificate-backed renewables
  capped at consumption, optional grid mix
- Readiness checks for undetermined electricity or heat mix, missing energy content and
  self-generated renewables

## 0.7.2
### Added
- End-to-end test suite (Playwright, 27 tests) against the production build in public-demo
  mode: main user flows, zero console/CSP errors, demo protections and security headers,
  axe-core accessibility on every page (light and dark), phone-width layout. Runs in CI.

### Fixed
- Public demo: exporting the demo ledger failed (HTTP 400) because the exported inventory's
  name starts with "Demo:". The reserved prefix now applies to ledger runs only, since demo
  inventories are protected by their source. Found by the new end-to-end tests.
- Factor search ranks results: matches in the factor name first, then the most specific
  name. "electricity uk" used to bury the UK grid factor among 154 results.

### Improved
- The chosen factor in the review override form is announced to screen readers (`role=status`)

## 0.7.1
### Security
- Public-demo mode: deletes disabled, 1 MB upload limit, per-visitor write rate limit (429
  with Retry-After), cap on stored visitor uploads (oldest removed, demo data kept), reserved
  `Demo:` names
- Security headers on every response, including a strict Content-Security-Policy; Angular's
  inline critical-CSS script is disabled so the policy needs no exceptions

### Improved
- Works on phones: the header wraps with a scrollable navigation row, dropdowns and grids fit
  the screen, and wide tables scroll inside their cards (checked on iPhone width, all pages)
- Accessibility: zero axe-core violations (WCAG 2.1 AA + best practice) on every page, light
  and dark: page headings, landmark for the demo banner, and a real button with
  `aria-expanded` for audit-trail rows
- "How it works" strip on the overview (measure, classify, plan, disclose)

## 0.7.0
### Added
- `openscope.disclosure`: ESRS E1-6 and IFRS S2 §29(a) GHG emissions tables with prior-year and
  base-year comparison, GHG intensity per net revenue, readiness checks (blocker / warning /
  info) and a generated basis of preparation; CSV, Markdown and JSON renderers
- `openscope disclose` CLI (exits non-zero when blockers exist, for use in CI pipelines)
- API: `GET /api/inventories/{id}/disclosure` and `/disclosure/export?format=csv|md|json`
- Dashboard **Disclosure** page: framework toggle, comparatives, revenue and ETS inputs,
  readiness panel, downloads
- Demo: 2024 inventory for the same fictional company (comparatives; no renewable tariff yet)

## 0.6.0
### Added
- `openscope.pathway`: decarbonisation pathway simulator with abatement levers (selectors,
  ramps, capex/opex/lifetime), merit-ordered marginal abatement cost curve without double
  counting, science-based target trajectories set separately for Scope 1+2 and Scope 3, and
  Monte Carlo uncertainty (P10/P50/P90, probability of meeting each target)
- `openscope pathway` CLI command; demo scenario `examples/pathway_demo_scenario.json`
  (illustrative assumptions)
- API: `POST /api/inventories/{id}/pathway`, `GET /api/pathway/demo-scenario`
- Dashboard **Pathways** page: scenario and lever editor (saved per inventory in the browser),
  target status tiles, trajectory chart with uncertainty band, MACC, lever table

## 0.5.0
### Added
- Bundled `useeio-1.3` dataset: US EPA Supply Chain GHG Emission Factors v1.3.0 (1,016 NAICS-6
  spend-based factors, kg per gas per 2022 USD), reconciled against EPA's published CO2e
- `openscope import-useeio` importer
- GWPs for all gases in the EPA dataset (HFC-23, HFC-143a, HFC-236fa, CF4, C2F6, C3F8, c-C4F8,
  C4F10, C6F14) and a `CO2E` pseudo-gas for components published only as CO2e
- The API serves `desnz-2025` and `useeio-1.3` by default; the demo's classification rules use
  real EPA factors, so the demo no longer depends on illustrative spend factors
- Searchable factor picker in the review queue; gzip responses

### Fixed
- SF6 AR6 GWP corrected from 24,300 to 25,200 (IPCC AR6 WG1 Table 7.SM.7)

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- The classifier's response schema lists factor ids as an enum only for catalogues of up to 200
  factors; larger catalogues use a string, still validated against the registry

## 0.4.1
### Added
- Public demo mode (`OPENSCOPE_PUBLIC_DEMO=1`): demo data loaded at startup, banner warning
  that data is public and temporary
- `render.yaml` Blueprint and deployment guide; "Deploy to Render" button
- Docker image listens on `$PORT`; CI smoke-tests the image with Render's settings

## 0.4.0
### Added
- REST API (`openscope.api`, FastAPI): inventories, line-level results with audit trails,
  factor search, classification runs, per-line review with audit log and supplier memory,
  export of reviewed spend to an inventory, demo loader; OpenAPI docs at `/docs`
- Persistence with SQLAlchemy (SQLite by default)
- Angular 22 dashboard (`web/`): overview with KPI tiles and charts, line explorer,
  Scope 3 review queue, factor browser, uploads; light/dark themes; chart/table toggles
- TypeScript client types generated from the OpenAPI spec (`npm run gen:api`), checked in CI
- Dockerfile (single image serving API + dashboard); CI builds and smoke-tests it
- Optional extra `openscope[api]`

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- Scope 3 category labels use the official GHG Protocol names

## 0.3.0
### Added
- `openscope classify`: hybrid ledger classification. Rules and supplier memory run first,
  then Claude (structured output limited to registry factor ids, batched, prompt-cached,
  low effort, server-side refusal fallbacks), then a confidence gate
- `openscope review-apply`: review CSV round-trip with validation, append-only JSONL audit
  log, supplier-memory learning, export to spend-based activities
- Bundled exclusion rules (payroll, tax, depreciation, finance, intercompany, donations, refunds)
- Evaluation (`--labels`): accuracy, coverage, auto-accept precision, per-category P/R
- Example 40-line ledger with labels, example rules, illustrative spend factors
- Optional extra `openscope[ai]`

## 0.2.0
### Added
- `openscope import-desnz`: importer for the UK DESNZ flat-format conversion factors workbook
- Bundled `desnz-2025` dataset (2,672 factors); `--dataset` option and `openscope datasets`
- Per-gas DESNZ factors are converted back to gas mass, so they can be recalculated under AR6
- `gwp_basis` on pre-aggregated factors, with a trace warning on mismatch
- Spend normalisation (`--fx`, `--price-index`): currency conversion + price-year deflation
- `price_year` on activities; `site` on results
- Market-based Scope 2 grid-average fallback for sites without market-based data
- UK demo inventory using only reference factors; units `fte_hour`, `million_litres`
- `FactorRegistry.to_csv`, `FactorRegistry.dataset`

### Added (assurance completion)
- **Per-figure evidence.** Every result line records the factor dataset, a canonical digest
  of the factor record used and the accounting methodology version, exposed per line through
  `GET /api/inventories/{id}/lines` and inside the assurance bundle. Supplier copy-on-write
  snapshots carry the evidence of the lines they inherit.
- **Preparer/approver segregation.** Where identities exist, the operator who prepared every
  inventory in a year cannot close that year; a second person must approve. Shared
  deployments are exempt because they have one operator by definition.
- **Assurance bundle.** `GET /api/periods/{year}/assurance` returns the lock, that year's
  restatements, every inventory with its preparer and per-line evidence, and a `sha256` over
  the content (excluding `generated_at`) that changes whenever the evidence does.
- **Recalculation events (first slice of base-year recalculation).**
  `POST /api/inventories/{id}/recalculations` re-runs the stored activities under the current
  factor registry as a new inventory and records a `recalculation` restatement, reporting
  `delta_tco2e` and `changed_lines`. The filed inventory is never mutated.

### Added (consolidation, slice 1)
- **Entity registry and group roll-up.** `POST /api/entities` registers legal entities and
  sites with an optional parent and active-year bounds (codes unique per tenant regardless of
  case); `GET /api/entities` lists them; `GET /api/consolidation/{year}` returns the year's
  total and scope totals, per-entity totals, per-site contributions, unmapped sites with the
  unattributed tonnage, and any activity filed in more than one inventory of the year. Scope 2
  is never added twice: where an inventory has both methods for a site, only market-based
  counts.
- **Hierarchy totals and intercompany elimination.** `hierarchy` reports each entity's own
  tonnage and its whole subtree; a Scope 3 purchase whose supplier matches another registered
  entity (code or name, case-insensitive) is an internal transaction, listed in `eliminations`
  with buyer and counterparty and subtracted into `group_tco2e`. Scope 1/2 lines are never
  eliminated. See [docs/CONSOLIDATION.md](docs/CONSOLIDATION.md).

### Changed
- `Inventory.total_t()` and the summary always report market-based Scope 2 (with fallback)
- Hotel nights are their own unit dimension (`night`) instead of a generic count

## 0.1.0
- Initial core engine: units, GWPs, factor registry, Scope 1/2/3, data quality, CLI
