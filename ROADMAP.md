# Roadmap

## v0.1 — Core engine ✅
- Unit-safe activity × factor calculations with per-gas GWP (AR5/AR6)
- Versioned CSV factor registry with provenance and status
- Scope 2 dual reporting, Scope 3 categories, data-quality scoring
- CLI + audit trail, CI, tests

## v0.2 — Real factor datasets ✅
- DESNZ flat-file importer + bundled DESNZ 2025 dataset (2,672 factors, AR6-recalculable)
- Spend normalisation: FX + price-year deflation with full trace
- Market-based Scope 2 fallback to grid average for uncovered sites
- UK demo inventory built only on reference factors

## v0.3 — AI-assisted Scope 3 spend classifier (flagship) ✅
- Ledger import with ERP column aliases
- Rules → supplier memory → Claude (schema-constrained, batched, prompt-cached) → review
- Confidence gate, review CSV round-trip, JSONL audit log, supplier memory learning
- Evaluation: accuracy, coverage, auto-accept precision on a labelled ledger

## v0.3.x
- Live benchmark on a larger labelled ledger; threshold calibration report
- Message Batches API for large ledgers (50% cost)

## v0.4 — API & dashboard ✅
- FastAPI service (OpenAPI docs), SQLAlchemy persistence (SQLite; Postgres-ready)
- Angular dashboard: overview, line explorer with audit trail, Scope 3 review queue, factor browser, upload
- Single Docker image; CI builds and smoke-tests it

## v0.4.x
- Public demo deployment
- Authentication and multi-tenant workspaces ✅ (closed provisioning, mandatory MFA/verification, sessions, shared throttles, PostgreSQL RLS)
- Supplier engagement view (top suppliers by emissions, data-quality upgrade targets)

## v0.5 — US EPA spend-based factors ✅
- USEEIO v1.3 supply chain factors (1,016 NAICS-6 commodities), per gas, reconciled with EPA
- Complete AR5/AR6 GWP table for the gases in the dataset

## v0.6 — Decarbonisation pathways ✅
- Abatement levers, marginal abatement cost curve, Monte Carlo uncertainty
- Science-based target trajectories per Scope 1+2 and Scope 3

## v0.6.x
- Grid decarbonisation path for Scope 2; cost uncertainty; saved scenarios on the server

## v0.7 — Climate disclosure ✅
- ESRS E1-6 / IFRS S2 §29(a) tables, comparatives, intensity, readiness checks, exports

## Later datasets
- US EPA GHG Emission Factors Hub (full), US residual mix (Green-e), consumption-based
  (import-adjusted) EU grid factors

## v0.8 — Energy and biogenic CO2 ✅
- ESRS E1-5 energy consumption and mix; biogenic CO2 outside the scopes

## v0.9 — EU electricity ✅
- AIB residual-mix (market-based) and production-mix (location-based) factors per country;
  the factors' generation mix fills the E1-5 energy mix

## v0.10 — Scope 3 Category 3 ✅
- Fuel- and energy-related activities derived from Scope 1 and 2 lines

## v0.11 — ESRS E1-4 targets ✅
- GHG emission reduction targets and lever contributions from pathway scenarios

## v0.12 — Factor editions ✅
- DESNZ 2024, 2025 and 2026, matched to each activity's year

## v0.13 — EU grid electricity ✅
- EEA GHG intensity of electricity generation, 27 Member States and EU-27, 2015–2025

## Later
- Partial ESRS Set 1 2024 E1-5/E1-6 XBRL tagging ✅ (35 metric mappings, category dimensions, version controls, validation and evidence bundles; not full filing support)
- Intensity targets and progress tracking for E1-4; energy content for vehicle-distance factors
- PCAF versioned attribution/estimation module ✅ (original seven classes; explicit financial controls and unsupported-method coverage)
- Supplier engagement milestone ✅ (encrypted quarantined evidence, manual/queued email invitations, immutable review history, explicit preview/apply/reverse inventory allocation; see [operations and limits](docs/SUPPLIER_ENGAGEMENT.md))

## Prioritized follow-up
1. Coverage/correctness audit and independent references — implemented; docs/audit/AUDIT.md.
2. Identity/isolation hardening — implemented controls with explicit residual risks; docs/IDENTITY_DEPLOYMENT.md.
3. PCAF versioned methods and valuation/currency/coverage controls — delivered for the original seven classes; see docs/PCAF_METHODOLOGY.md for unsupported current-standard classes/options.
4. Supplier evidence/delivery, immutable history and controlled incorporation — delivered in v0.14.0; see [operations and limits](docs/SUPPLIER_ENGAGEMENT.md) and [verification](docs/SUPPLIER_VERIFICATION.md).
5. Broader versioned inventory-XBRL mapping/validation — delivered in v0.15.0; see [controls and limits](docs/XBRL_CONTROLS.md) and [verification](docs/XBRL_VERIFICATION.md).
6. Open follow-up: revised-taxonomy mapping after applicability review, narrative/target coverage and full formula/filing-package requirements; no filing-compliance claim.

“Delivered” refers to the implemented alpha workflow, not turnkey production operations or
complete accounting coverage. Real SMTP/ClamAV configuration and worker scheduling remain
operator responsibilities. Company-level allocations remain estimates requiring human
upstream/double-count review; the allocation interface currently uses editable JSON.
