> **Latest milestone:** [PCAF methodology/valuation/currency verification](PCAF_VERIFICATION.md).
> This file retains the preceding audit/identity increment's verification history.

# Current verification — audit and identity/isolation increment

Base: `c2bbe3ec6ceaab06cb8f153e444a7ff9a34d6b52`, branch `hardening/audit-identity`.
The earlier implementation's 200-test report is historical, not this increment's evidence.

## Executed locally

| Check | Result |
|---|---|
| All Python test files, fresh process per file | **244 passed, 0 failed, 0 errors, 0 skipped** |
| Independent correctness/coverage reference file (included above) | **28 passed** |
| Identity hardening file (included above) | **9 passed**, including concurrent recovery-code reuse rejection |
| Real PostgreSQL 17.7 restricted-role isolation file (included above) | **5 passed** |
| XBRL regression file (included above) | **7 passed**, including blocked-readiness and conflicting-fact rejection |
| Factor integrity/provenance manifest | **6 datasets / 9,363 factors** matched |
| Ruff check / format | Passed; **86 files** formatted |
| Mypy | Passed; **46 source files** |
| OpenAPI + Angular type generation | Regenerated |
| TypeScript application type check | Passed |
| Prettier source check | Passed |
| Production frontend build | Passed; browser suites rerun against this final build |
| Frontend unit tests | **13 passed** |
| Legacy desktop/mobile/accessibility browser suite | **27 passed** |
| Workspace and MFA browser suite | **2 passed** |

The backend acceptance result comes from `python scripts/verify_backend.py`, with
`OPENSCOPE_TEST_POSTGRES_OWNER` set to the local isolated owner URL. All assertions run;
per-file machine-readable results (local artifact: `audit/test_results.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)) are checked in. Single-process
attempts exceeded this sandbox's 2 GB memory near the end and are **not** presented as
successful runs. The per-file process boundary bounds retained application registries.
A test-only garbage collection fixture releases dependency-closure cycles between API tests.

Frontend tools require Node 22 **on PATH**, including worker processes. An initial attempt
invoked Node 22 only for the Angular parent; Vitest workers failed to start. Re-running
with the Node 22 binary directory on PATH passed all 13 unit tests. Browser tests ran
against the compiled application and real HTTP servers, not mocked component screenshots.

## What the security checks exercise

- Authentication/registration defaults, mandatory verification/MFA gating, secure provisioning.
- Verification, activation, generic recovery responses, expiry/single use, session lifecycle.
- TOTP setup/confirmation and encrypted storage, hashed recovery codes, concurrent reuse.
- Password reset/change, MFA recovery, session revocation and deactivation boundaries.
- Shared DB rate counters across restarts/concurrent database engines.
- Encrypted SMTP outbox leases, delivery, TLS transport invocation and body erasure using
  a fake transport, **not a real email provider or inbox**.
- Real PostgreSQL non-owner/NOBYPASSRLS runtime: omitted-tenant-predicate raw SQL cannot
  reveal other tenants; forged inserts and parent links fail; updates/deletes cannot see
  another tenant; pool/transaction settings reset; elevated runtime roles fail startup.
- Tenant boundary remains effective even after an extra permissive policy is introduced.
- Actual supplier capability HTTP access resolves minimal identity then uses tenant RLS.
- Browser authenticator enrollment → recovery-code sign-in → all-other-session revocation;
  existing workspace/PCAF/XBRL/supplier/second-tenant workflow continues working.

## Important limits

Read the [coverage matrix](audit/AUDIT.md) and [deployment threat model](IDENTITY_DEPLOYMENT.md).
This is an implemented engineering increment, not an external penetration test, production
rollout, hosted CI result or certification. Database admins and arbitrary application-code
compromise are outside the RLS boundary; SQLite has ORM filters but no RLS. No real SMTP
provider, SSO, passkey/WebAuthn, automated encryption-key rotation or external audit sink
was validated. Docker smoke expectations were updated for secure defaults but the image
was not rebuilt locally in this increment.

PCAF remains supplied-emissions attribution for seven classes: asset-specific estimation,
valuation dates, currency/FX controls and broader methodology evidence remain open.
Supplier uploads/delivery/history/incorporation remain open. XBRL remains four partial
2024 E1-6 tags, not a filing package or complete ESRS mapping. The historical
`XBRL_VALIDATION.json` / `examples/esrs_sample.xbrl` record an earlier Arelle 2.48.1 sample
run against the official taxonomy, with 883 expected missing-disclosure informational
messages. That external taxonomy validation was **not rerun** for this increment; current
Python tests do validate the strengthened export boundaries and arithmetic conflicts.

## Reproduce

```sh
pip install -e '.[dev]'
ruff check . && ruff format --check . && mypy src
python scripts/audit_factors.py --check
# Isolated test owner only; fixture creates/drops a random schema and role:
export OPENSCOPE_TEST_POSTGRES_OWNER='postgresql+psycopg://.../openscope_test'
python scripts/verify_backend.py
cd web
# Ensure supported Node 22 is on PATH for parent AND workers.
npm ci
npm run gen:api
npx prettier --check 'src/**/*.{ts,css}'
npx tsc --noEmit -p tsconfig.app.json
npx ng test --watch=false
npx ng build
npx playwright install chromium
npx playwright test
npx playwright test --config playwright.workspaces.config.ts
```

The PostgreSQL owner URL must never point to a customer database. Hosted CI has a dedicated
PostgreSQL 17 service job; its success is not claimed until it runs on the user's fork.
