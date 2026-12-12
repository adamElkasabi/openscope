# Financed emissions, tagging, workspaces and supplier engagement

## Run a private authenticated deployment

```sh
pip install -e '.[api]'
cd web && npm ci && npm run build && cd ..  # Node 22.22+ recommended
export OPENSCOPE_STATIC_DIR=web/dist/web/browser
export OPENSCOPE_AUTH_ENABLED=1
export OPENSCOPE_DB_URL=sqlite:///./openscope-private.db
uvicorn openscope.api.app:app --host 0.0.0.0 --port 8000
```

Serve behind HTTPS in production. Secure cookies are **on by default**. For localhost
HTTP development only, set `OPENSCOPE_COOKIE_SECURE=0`. Open `/account`, choose **New
workspace**, and register an administrator. Additional users can be created by a workspace
administrator on that page. Each account belongs to one workspace. Email addresses are
case-insensitive and globally unique. The server, never a supplied tenant header, selects
the workspace from the authenticated session.

`OPENSCOPE_AUTH_ENABLED` defaults to `0` for backward compatibility with existing
single-user installations. **In that mode the server is not private: all records in the
legacy workspace are shared.** Set it to `1` before exposing a private deployment.
`OPENSCOPE_PUBLIC_DEMO=1` and authentication are mutually exclusive.

### Security and administration

- Passwords use salted scrypt (N=16384, r=8, p=1). Minimum 12, maximum 256 characters.
- Opaque 256-bit session tokens are SHA-256 hashed in the database. Cookies are
  HttpOnly, Secure by default, SameSite=Strict, path `/`. Sessions expire after 12 hours;
  logout revokes the server-side token, and re-login rotates the current browser session.
- Admins manage users; members write workspace records; viewers have GET-only access.
  Existing classification audit entries are stamped with the authenticated email,
  not an impersonated reviewer supplied by the client.
- Every request has a fresh, tenant-scoped ORM session. Filters cover inventories,
  calculation lines, classification runs/lines/audits, supplier classification memory,
  PCAF portfolios and supplier requests. Unknown and cross-tenant IDs both return 404.
  Bulk ORM update/delete is deliberately prohibited on tenant sessions.
- Cross-origin writes are rejected unless the origin is explicitly allowed. Keep browser
  UI and API on one origin; do not use wildcards in `OPENSCOPE_CORS_ORIGINS`. SameSite=Strict
  cookies intentionally do not support cross-site embedded authenticated deployments.
- Login/registration have per-process IP throttling (20 attempts/10 minutes). Put a shared
  rate limiter and request-body limits at your reverse proxy for multi-worker deployments.
- Set `OPENSCOPE_REGISTRATION_ENABLED=0` after provisioning workspaces to close public
  sign-up. Workspace admins can still create members.
- No email verification, invitation mail transport, password reset, MFA, SSO, workspace
  switching, account removal UI, row-level PostgreSQL security or independent security audit
  is claimed. Administrators must use trusted provisioning and operational controls.
- Default security headers prohibit framing. `OPENSCOPE_FRAME_ANCESTORS` may override the
  CSP framing directive for trusted embedding. Never use `*` with confidential data; the
  shared, non-authenticated development preview uses it only for the preview iframe.

### Existing databases

On startup an additive, idempotent migration adds `tenant_id='legacy'` to historical
inventories, lines, runs and audit entries. Supplier memory moves to
`tenant_supplier_memory` with a `(tenant_id, key)` composite primary key; historical
supplier memory is copied under `legacy`, without deleting the original table. Existing
rows are **never assigned to a new registrant**. Authenticated workspaces cannot access
legacy records. Back up your database before upgrade; have a trusted administrator plan
any explicit legacy-data ownership transfer. This is not a replacement for a full
migration framework for rolling, multi-instance upgrades.

## PCAF financed emissions

Dashboard: `/pcaf`. Library: `openscope.pcaf`. API:

- `POST /api/pcaf/calculate` validates and calculates without persistence.
- `POST /api/pcaf/portfolios` calculates and saves an auditable input/result snapshot.
- `GET /api/pcaf/portfolios` and `GET /api/pcaf/portfolios/{id}` retrieve workspace snapshots.

Use `examples/pcaf_portfolio.json` as a request body. Monetary values in a portfolio must
share currency and compatible valuation dates; emissions are always **tonnes CO2e**, not
kg. Attribution is outstanding amount / denominator, applied independently to supplied
Scope 1, 2 and 3. Accepted asset classes and explicit denominator bases:

| Asset class | API value | Denominator |
|---|---|---|
| Listed equity and corporate bonds | `listed_equity_corporate_bonds` | `evic` (enterprise value including cash) |
| Business loans and unlisted equity | `business_loans_unlisted_equity` | `total_equity_plus_debt` |
| Project finance | `project_finance` | `project_equity_plus_debt` |
| Commercial real estate | `commercial_real_estate` | `property_value_at_origination` |
| Mortgages | `mortgages` | `property_value_at_origination` |
| Motor vehicle loans | `motor_vehicle_loans` | `vehicle_value_at_origination` |
| Sovereign debt | `sovereign_debt` | `ppp_adjusted_gdp` |

For business lending to listed borrowers, use the EVIC-based listed-company method;
this module's business-loan method explicitly covers the unlisted equity-plus-debt basis.
For property/vehicle lending, factors above 100% are capped at 1. Other inconsistent
exposures above their denominator are rejected. Supply the appropriate underlying asset
emissions boundary (e.g. building operational emissions for property). Sovereign users
must supply production-based emissions excluding LULUCF on the sovereign Scope 1 input;
consumption-based and LULUCF disclosures are not calculated here.

The result contains scope totals, line traces and warnings, exposure-weighted quality
(1 best, 5 weakest), and Scope 3 exposure coverage. Missing Scope 3 is `null`, never a
measured zero; the known Scope 3 subtotal excludes missing values and explicitly reports
coverage. Zero-exposure portfolios return null weighted quality/coverage. Quality is
user-assessed, not inferred or certified. Different emissions/reporting years are flagged.

Reference: [PCAF Global GHG Accounting and Reporting Standard, Part A]
(https://carbonaccountingfinancials.com/standard). This implementation is a supplied-data
attribution module, not complete support for every PCAF estimation option, sector factor,
asset-class disclosure, securitisation, facilitated emission or avoided-emission method.
It does not silently add its results to existing inventories (avoiding double counting).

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
capability-token lookup is the only intentionally unscoped database read, returns one
request only, and does not expose internal tenant IDs/contact emails or review metadata.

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
