# Broader XBRL milestone — implementation plan and acceptance gates

Base: published supplier snapshot `1ca96de92d091685df0dc3632dba4a26a8c0d9ba` plus documentation correction `db68a20`. Read/review first: disclosure metrics/units, service authorization and comparative resolution, existing four-concept exporter/tests, dashboard, official EFRAG Set 1 taxonomy schema and E1-5/E1-6 definition relationships.

## Scope decisions

- Extend the existing ESRS inventory disclosure, not arbitrary report authoring: E1-5 energy/mix; E1-6 totals, all fifteen GHG Protocol Scope 3 category dimensional mappings, ETS percentage, biogenic CO2 by scope and revenue-based GHG intensity where source data/units are adequate.
- Explicit allowlisted taxonomy ID and immutable mapping metadata. Support 2024 Set 1 (namespace 2023-12-22); disclose the September 2026 revised draft separately as unsupported. Do not silently substitute a taxonomy based on reporting year or claim to decide legal applicability.
- Maintain honest unmapped/missing facts, mapping versus populated coverage, source and export units, scale/percentage conversions, duplicate/conflict checks and comparative periods. No extension concepts invented to hide gaps.
- Built-in validation covers the generated supported subset and is labelled as such. Independent Arelle verification checks the actual official DTS, dimensions and UTR, separately from formula/disclosure completeness and ESEF filing compliance. No arbitrary URL/XML validation endpoint or on-request taxonomy download.
- API and dashboard share taxonomy/comparative options, validation report and export gates. Existing tenant, MFA and authorization boundaries remain unchanged.

## Pass/fail gates

1. Official-source provenance: hashed downloaded package/schema/definition evidence; every mapped concept/dimension/member exists with verified types/periods. Reject unsupported taxonomy IDs, URLs or namespace mixtures.
2. Known independent values: percent display 25 becomes XBRL pure 0.25; tCO2e per million currency becomes tCO2e per currency divided by one million; MWh retained; selected Scope 2 totals not summed twice. Missing is omitted, zero is a real fact.
3. Correct duration contexts, units, dimensions, entity IDs; identical duplicate aspects deduplicated; conflicting duplicates rejected. Comparative context semantics cannot be lost when prior/base share a year. Base-only category rows must not disappear.
4. Fail closed for blocking disclosure checks, invalid years/period order/entity schemes/nonfinite/negative unsupported quantities, missing currency for populated intensities, mismatched row units, broken references and invalid dimensional combinations.
5. Independent processor gate: generated broad synthetic facts pass actual Arelle schema/XBRL/dimension/UTR validation against the official taxonomy; a deliberately corrupted instance fails. Record processor version, package hash, validation scope and limitations. Never present formula completeness or filing certification as passed by association.
6. Coverage gate: disclose unmapped source rows/reasons and missing data separately; counts describe application rows/facts, not percentage of all ESRS requirements. All outputs explicitly not filing-compliant.
7. Isolation/API/browser gate: foreign current/prior/base inventory IDs denied, invalid pin rejected, validation/export use identical inputs, visible validation errors and stale-preview protection. Existing calculation/supplier/identity regressions pass.
8. Delivery: updated README/roadmap/docs/version metadata, generated API types, full backend (including real PostgreSQL), frontend build/unit/browser, lint/type checks and reproducible validation artifacts. Local verification distinguished from any hosted CI result.

## Primary reference

EFRAG ESRS XBRL Taxonomy project: https://www.efrag.org/en/projects/esrs-xbrl-taxonomy/exposure-draft-consultation

2024 Set 1 package: https://xbrl.efrag.org/downloads/ESRS-Set1-XBRL-Taxonomy.zip

Official package SHA-256 observed at acquisition: `f9dab98514dbb27b53f6bf94cb1980920e6029d5d21963677954275c217850b3`.

The official page distinguishes the August 2024 Set 1 taxonomy from the September 2026 revised draft and explains that digital tagging rules are a separate regulatory step. This increment supports neither all ESRS disclosures nor a filing package.
