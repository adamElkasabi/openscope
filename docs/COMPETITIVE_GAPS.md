# Competitive gaps and the order we should close them

Research date: **2026-12-24**. This is a usefulness review of the products OpenScope is
most often compared with, filtered to gaps that would change what a carbon accountant can
do here — not a parity checklist. Every claim below comes from the vendor's own public
material or the regulator's text, cited inline. Nothing here asserts that a competitor is
wrong, compliant or better; it records **what they ship** and **what we would have to
prove** to call the same capability done.

Related: [assurance pack slice 1](ASSURANCE_PACK.md) · [methodology](methodology.md) ·
[coverage audit](audit/AUDIT.md) · [identity and deployment](IDENTITY_DEPLOYMENT.md).

## What OpenScope already covers

| Area | Where it lives | State |
| --- | --- | --- |
| GHG inventory from activity CSV, AR5/AR6, Scope 1/2 location + market + Scope 3 | `src/openscope/accounting`, [methodology](methodology.md) | complete, tested |
| Line-level trace: factor id, source, status, GWP set, data-quality score, derived-from | `GET /api/inventories/{id}/lines` | complete |
| Spend classification with reviewer attribution and audit trail | `src/openscope/classify`, [classification](classification.md) | complete |
| PCAF financed emissions, 7 asset classes, frozen valuation baselines | `src/openscope/pcaf`, [PCAF](PCAF_METHODOLOGY.md) | partial (7 of 10 classes) |
| Supplier engagement portal, evidence, lineage and immutability | `src/openscope/suppliers`, [suppliers](SUPPLIER_ENGAGEMENT.md) | complete for its scope |
| XBRL tagging of inventory figures (E1-5/E1-6, Scope 3 dimensions) | `GET /api/inventories/{id}/disclosure/xbrl` | partial voluntary coverage |
| Multi-tenant identity: MFA, RLS on every tenant table, viewer read-only role | [identity](IDENTITY_DEPLOYMENT.md) | complete |
| Period closure, restatements, per-figure evidence, recalculation events, auditor role | [assurance pack](ASSURANCE_PACK.md) | **shipped** |

## Ranked gaps

Sizes are engineer-weeks for this codebase at its current test standard, including the
contracts and docs that would have to move with the code.

| # | Gap | Why it decides deals | Size | Priority |
| --- | --- | --- | --- | --- |
| 1 | Assurance trail: locked periods, restatements, auditor access, per-figure evidence | ISSA 5000 assurance from 15 Dec 2026 asks for immutable change history, locked periods with recorded restatements and auditor read-only access | 2–3 | **Tier 1 — slice 1 shipped** |
| 2 | Consolidation and base-year recalculation | Every group reporter re-states the base year when structure or factors change | 3–4 | Tier 1 — recalculation, roll-up, hierarchy and elimination shipped; group base-year run open |
| 3 | ESRS E1 completion (E1-1/2/3/7/8/9 plus datapoint gap analysis) | Buyers compare against a full E1 datapoint set, not two totals | 3 | Tier 1 |
| 4 | Global factor coverage: Cornerstone EEIO, eGRID, IEA electricity | Non-UK/US-EPA spend and US market-based Scope 2 are the first questions | 1–2 per source | Tier 1 |
| 5 | CBAM declarant module | Definitive period started 1 Jan 2026; first declaration 30 Sept 2027 | 4–6 | Tier 1 |
| 6 | PACT product-footprint exchange (Methodology V3) | OEMs contractually require PACT; V2 is deprecated | 3 | Tier 2 |
| 7 | Ingestion: bill/PDF extraction and an ingestion API | Everyone else removes the spreadsheet step | 3–5 | Tier 2 |
| 8 | Energy attribute certificate lifecycle (EAC/REC retirement) | Market-based Scope 2 without retirement evidence is an audit finding | 2–3 | Tier 2 |
| 9 | Multi-framework outputs (GRI, CDP, CARB SB 253/261, SFDR, ASRS, VSME) | One dataset, several filings; today we export one voluntary XBRL profile | 4–6 | Tier 2 |
| 10 | Benchmarking and SBTi target tooling | Nice to have once the numbers are trusted | 3–4 | Tier 2 |
| 11 | Enterprise plumbing: SSO/SAML, SCIM, per-tenant keys, webhooks | Procurement blocks, not accountants | 3–4 | Tier 3 |
| 12 | Auditor portal accounts and per-datapoint ownership | Role separation already suffices at our size | 2 | Tier 3 |

Deliberate non-goals (do not build): a full ESG suite (E2–E5, S1–S4, G1), offsets or PPA
marketplaces, "AI agent" branding, and a SOC 2 programme before a paying tenant asks.

## Gap detail and acceptance criteria

### 1. Assurance trail (Tier 1, slice 1 shipped)

Vendors: Persefoni ships a **Footprint Ledger with version control, period locks and
methodology versioning**; Sweep ships approval workflows; Omnibus-era assurance guidance
put **auditor read-only access and per-datapoint owner/validator/contributor roles** into
table stakes ([persefoni.com](https://www.persefoni.com/platform),
[sweep.net](https://www.sweep.net/platform), [orki.green ESRS/Omnibus brief](https://orki.green)).
ISSA 5000 applies to periods beginning on or after **15 Dec 2026** and expects lineage,
immutable change history, locked periods with recorded restatements, labelled estimates,
preparer/approver segregation and auditor read-only access
([horizonesg.global](https://www.horizonesg.global), [rebalanceimpact](https://rebalanceimpact.com)).

**Acceptance criteria, assurance slices 1–2** (all met, see the pack document):

- `POST /api/periods/{year}/lock` closes a year once; a second attempt returns 409.
- `DELETE /api/inventories/{id}` returns 409 for an inventory in a closed year.
- Creating an inventory for a closed year returns 409 unless `restatement_reason` is
  supplied; the restatement stores year, superseded id, replacement id, reason and actor.
- `GET /api/periods` lists locks and restatements for the tenant; locks and restatements
  are immutable at the ORM and PostgreSQL policy level.
- A user with role `auditor` can read everything and write nothing.
- Every result line stores the factor dataset, a canonical digests of the factor record used
  and the methodology version (`evidence`), exposed per line and inside the bundle.
- Closing a year requires a second person when the deployment has identities: the operator
  who prepared every inventory in that year cannot approve it.
- `GET /api/periods/{year}/assurance` returns lock, restatements, inventories, preparers and
  per-line evidence with a stable content digest.
- `POST /api/inventories/{id}/recalculations` re-runs stored activities under current factors
  as a new inventory plus a `recalculation` restatement, reporting the delta.

**Still open for tier 1**: signed bundles (digest ≠ authorship), a per-datapoint
owner/validator/contributor model, time-boxed auditor seats, and an XBRL/archive export of a
closed year.

### 2. Consolidation and base-year recalculation (Tier 1, 3–4 weeks)

**Recalculation shipped** (see the assurance pack): a stored inventory can be re-run under
the current factor registry as a new inventory with a recorded trigger, delta and restatement.

**Roll-up shipped** (see [group consolidation](CONSOLIDATION.md)): an entity registry whose
codes match activity sites, a year's consolidated view by entity and scope with the single-
inventory Scope 2 rule, unmapped sites kept visible, and duplicate active ids reported.

**Hierarchy and elimination shipped** (same document): `subtree_tco2e` per entity, and Scope 3
purchases whose supplier matches another registered entity (code or name) are subtracted from
`group_tco2e` and listed with buyer and counterparty.

What is still missing is the *group base-year run*: restating every year back to the base year
when the structure or the factors change, with the trigger recorded once for the whole group.
That is the remaining 1–2 weeks.

**Acceptance criteria**: an entity/site hierarchy with effective dates; inventory roll-up
across entities with intercompany elimination; a base-year recalculation run that records
the trigger (structural change, factor change, error), the affected years and produces the
comparative figures the reporting layer already renders; every recalculated year goes
through gap 1's lock and restatement trail.

### 3. ESRS E1 completion (Tier 1, ~3 weeks)

We tag E1-5/E1-6 and all fifteen Scope 3 category dimensions. E1-1 (transition plan),
E1-2 (policies), E1-3 (actions and resources), E1-7 (removals and credits), E1-8 (internal
carbon pricing) and E1-9 (anticipated financial effects) are absent, which
[methodology](methodology.md) already admits. Note the direction of travel: Omnibus I
(Directive (EU) 2026/470) narrows scope to undertakings above 1,000 staff **and** €450m
turnover, and Delegated Regulation (EU) 2026/1563 (in force 10 Nov 2026, first applied to
FY2027) cuts more than 60% of datapoints ([orki.green](https://orki.green)). Building
datapoints that are being deleted is wasted work.

**Acceptance criteria**: a datapoint gap analysis against the simplified set shipped as a
checked-in table (concept → covered/absent → owner), plus populated E1-1/E1-3/E1-9 figures
with the same tagging, validation and trace guarantees as E1-5/E1-6. E1-7 and E1-8 only if
a design partner reports them.

### 4. Global factor coverage (Tier 1, 1–2 weeks per source)

Cornerstone's free EEIO dataset (CC BY-SA 4.0; 148 countries × 405 sectors, ~60k factors,
2026 baseline) closes the non-UK/US spend gap immediately; it also republishes eGRID and
the EPA GHG Emission Factors Hub, and roughly 85% of US Scope 2 CDP reporters use eGRID
([cornerstonedata.org](https://cornerstonedata.org), [watershed.com](https://watershed.com)).
We ship DESNZ plus USEEIO today.

**Acceptance criteria per source**: importer with pinned source hash and license note in
`NOTICE`; factor ids follow the existing `<SOURCE>-<YEAR>-<code>` convention; unit and
boundary handling documented in [methodology](methodology.md); a determinism test that
re-running the importer produces byte-identical factor rows; existing contract fixtures
untouched.

### 5. CBAM declarant module (Tier 1, 4–6 weeks)

The definitive period started 1 Jan 2026 with a 50 t/year exemption, first declaration due
**30 Sept 2027** for 2026 imports, default-value mark-up of 10% (2026) rising to 30% (2028),
an operator Excel template published 18 Dec 2026 and the transitional portal closing 4 Jan
2027 ([taxation-customs.ec.europa.eu](https://taxation-customs.ec.europa.eu),
[cagesuite](https://cagesuite.io)). OpenScope measures emissions; it does not yet declare
goods.

**Acceptance criteria**: embedded-emissions calculation per CN code from supplier data;
declarant registry of importers and installations; the operator template import/export in
both directions; a validation report that fails closed on missing CN code, default values
and mark-up year; a declaration artefact with the evidence bundle attached.

### 6. PACT product footprint exchange (Tier 2, ~3 weeks)

PACT Methodology V3 (April 2025, updated Dec 2025) and Technical Specifications v3.0.3
(18 Nov 2025) define the `ProductFootprint` JSON with declared unit, reference period and a
five-dimension data-quality rating; V2 is deprecated from 1 Apr 2026 and OEMs already
require PACT from suppliers ([wbcsd.org](https://www.wbcsd.org),
[greencalculus](https://greencalculus.com)).

**Acceptance criteria**: `GET /api/footprints` emitting spec-shaped records with stable ids
for one product and period; DQR computed from our existing data-quality scores with the
mapping documented; a conformance test against the published JSON schema pinned by hash.

### 7. Ingestion (Tier 2, 3–5 weeks)

Every competitor removes the spreadsheet step: Watershed decomposes purchases with AI into
materials and processes, Persefoni maps factors in natural language, Sweep imports from CDP
Supply Chain, EcoVadis and SBTi ([watershed.com](https://watershed.com),
[persefoni.com](https://www.persefoni.com/platform), [sweep.net](https://www.sweep.net)).
We shipped a deliberate gap note in [methodology](methodology.md).

**Acceptance criteria**: an ingestion API (`POST` batches with idempotency keys) plus a
bill/PDF extractor that produces the existing activity CSV contract; every extracted row
carries provenance (file hash, page, model version) and lands in normal review, never
straight into an inventory.

### 8. EAC/REC retirement lifecycle (Tier 2, 2–3 weeks)

Market-based Scope 2 already exists here, but retirement evidence does not.

**Acceptance criteria**: certificate records (registry, serial range, vintage, generator,
retirement date, beneficiary); matching to sites and periods with double-count rejection;
market-based totals refuse to include unmatched certificates; retirement documents attach to
the same evidence bundle as the inventory.

### 9. Multi-framework outputs (Tier 2, 4–6 weeks)

Envizi reuses answers across frameworks, Novisto covers 25+ taxonomies, Workiva ships CBAM
and XBRL tagging ([cfoshortlist](https://cfoshortlist.com)). We have one voluntary ESRS
profile.

**Acceptance criteria**: a mapping layer from our datapoints to at least GRI, CDP climate
and CARB SB 253/261, where a single source datapoint can serve several frameworks and an
unmapped framework datapoint is reported as a gap rather than silently blank.

### 10. Benchmarking and SBTi tooling (Tier 2, 3–4 weeks)

Watershed models scenarios against an SBTi pathway; Sweep has MAC/abatement curves.

**Acceptance criteria**: sector intensity comparison from a pinned public dataset, and a
target pathway check that states its source version and refuses to guess a sector.

### 11–12. Enterprise plumbing and auditor accounts (Tier 3)

SSO/SAML and SCIM are procurement requirements, not accounting ones; per-tenant API keys
and webhooks follow the same identity work ([IDENTITY_DEPLOYMENT.md](IDENTITY_DEPLOYMENT.md)
documents the current single-tenant-per-deployment boundary). Auditor *accounts* are less
urgent than the read-only role we just shipped: an auditor can be invited as `auditor`
today.

## How to use this document

Each acceptance-criteria block is written so it can become a test or a review checklist.
When a gap closes, move its block into the relevant guide, record the evidence in
[VERIFICATION.md](VERIFICATION.md) and delete it from here. Nothing in this file is a
promise of a date.
