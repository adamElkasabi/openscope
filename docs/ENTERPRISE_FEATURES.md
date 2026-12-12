# Financed emissions, tagging, workspaces and supplier engagement

## Current identity and isolation setup

Authentication, verified email and MFA are now on by default; public registration is closed.
See [identity deployment](IDENTITY_DEPLOYMENT.md) for trusted provisioning, SMTP/outbox,
recovery, session controls and PostgreSQL RLS. This supersedes the initial opt-in design.
The [audit](audit/AUDIT.md) records implemented controls and open PCAF/supplier/XBRL gaps.

Historic records remain `legacy` and are not assigned to new users. Back up before a
controlled migration. SQLite provides ORM-only isolation; use the restricted PostgreSQL
role from the deployment guide for confidential data.

## PCAF financed emissions — current versioned milestone

Use [PCAF methodology and financial controls](PCAF_METHODOLOGY.md) and
[current PCAF verification](PCAF_VERIFICATION.md). The dashboard now uses schema version 2:
asset-specific data, explicit reporting/origination/valuation dates, sourced currency rates,
reported/physical/economic estimation methods, separate Scope 3 quality and reconciled
portfolio exclusions. Old unversioned snapshots remain viewable and explicitly legacy.

- `GET /api/pcaf/methodology`: pinned standard and honest coverage matrix.
- `GET /api/pcaf/templates`: 36 **synthetic** validated class/method templates.
- `POST /api/pcaf/calculate`: validate/calculate without saving.
- `POST /api/pcaf/portfolios`: persist a new normalized input/result snapshot.
- `GET /api/pcaf/portfolios` and `GET /api/pcaf/portfolios/{id}`: tenant-scoped retrieval.

Start with `examples/pcaf_v2_portfolio.json`. The edition pin is PCAF Part A 2025,
January 2026 document revision. There are seven calculated asset classes, not all ten
in that edition; unsupported positions must be disclosed as exclusions with reasons.
This is not certification or complete PCAF/filing compliance.

## ESRS XBRL tagging

Dashboard: `/tagging`. API:

- `GET /api/inventories/{id}/disclosure/tagging` reports mapped and unmapped rows.
- `GET /api/inventories/{id}/disclosure/xbrl?entity_identifier=...&entity_scheme=...`
  downloads an XBRL XML instance. Optional `prior_id` / `base_id` use the same tenant checks.

The exporter pins the published **2024 ESRS Set 1 taxonomy**, namespace
`https://xbrl.efrag.org/taxonomy/esrs/2023-12-22`, entry point `esrs_all.xsd`.
It does **not** silently switch to the revised 2026 draft.

Four verified E1-6 concepts are mapped: GrossScope1GreenhouseGasEmissions,
GrossLocationBasedScope2GreenhouseGasEmissions,
GrossMarketBasedScope2GreenhouseGasEmissions, GrossScope3GreenhouseGasEmissions.
Concept names/types were checked against the official `common/esrs_cor.xsd`. Values use
`utr:tCO2e`, the XBRL Unit Type Registry's greenhouse-gas unit. Contexts use the provided
entity identifier/scheme and calendar-year start/end dates; current, prior and base periods
are supported, with duplicate same-year facts suppressed. Values are rounded to three
decimal places; nulls are omitted and XML metacharacters are escaped. Conflicting
same-year facts are rejected rather than silently discarded.

**This is partial, voluntary numeric tagging, not an ESEF filing package**. Total emissions,
Scope 3 category dimensions, energy, targets, intensity, narratives and all other unmapped
rows are listed in the coverage report rather than assigned fabricated tags. Review
existing disclosure readiness issues before exporting. Fiscal non-calendar years, iXBRL,
full dimensional/formula validation, extension taxonomies, assurance and legal filing
conformance are out of scope. The bundled example instance was also checked with Arelle
2.48.1 against the complete official taxonomy: no XBRL/schema errors were reported;
expected missing-disclosure formula messages confirm that the report is partial. See
[XBRL validation evidence](XBRL_VALIDATION.json). Check the taxonomy and reporting rules applicable to your
period with your reporting adviser.

Official source: [EFRAG ESRS XBRL taxonomy]
(https://www.efrag.org/en/projects/esrs-xbrl-taxonomy/exposure-draft-consultation).

## Supplier engagement

Internal dashboard: `/suppliers`. External form: `/supplier-portal#token=...`.

1. Create a request with supplier, contact email, reporting year and 1–90 day expiry.
2. Copy the one-time-displayed link and deliver it through a trusted channel. No email
   is sent. Tokens are 256-bit random, hashed at rest and placed in a URL fragment so
   they are not sent in HTTP URLs/access logs. The portal uses an Authorization header.
3. Suppliers see only their request, submit annual gross Scope 1 and location-based
   Scope 2, optional market-based Scope 2/Scope 3, methodology, contact, assurance flag
   and optional HTTPS evidence reference. Evidence links are not fetched by the server.
4. Submission locks the form. Internal reviewers accept or request changes with a note.
   Suppliers see feedback and may resubmit only when changes are requested. Review
   identity/time is recorded; authenticated reviewers cannot impersonate another email.
5. Revocation/expiry invalidates the link. Invalid, expired and revoked tokens give the
   same 404; unauthenticated missing tokens give 401. Lists never expose tokens.

Acceptance records evidence only; it does not automatically replace inventory totals or
improve data-quality scores. There is no email automation or evidence-file upload. The
minimal capability resolver identifies a tenant/request, then reads supplier data through
tenant ORM filters and PostgreSQL RLS. The portal returns one request only, and does not
expose internal tenant IDs/contact emails or review metadata.

## Verification

```sh
pip install -e '.[dev]'
pytest
ruff check . && ruff format --check . && mypy src
cd web
npm ci
npm run gen:api
npx prettier --check 'src/**/*.{ts,css}'
npx ng test --watch=false
npx ng build
npx playwright install chromium
npx playwright test
npx playwright test --config playwright.workspaces.config.ts
```

The workspace browser test exercises real authentication/cookies, PCAF save/reload,
XBRL download, a supplier in a separate browser context, internal acceptance, tenant
isolation and logout. Python tests additionally verify denied cross-tenant IDs and
comparatives, independent supplier memory, session expiry/revocation, roles, CSRF origin
checks, invitation expiry/revocation and idempotent historical migration.
