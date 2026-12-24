# Supplier milestone acceptance — v0.14.0

> **Milestone history:** the counts and original paths below describe that increment,
> not the current tree. For current acceptance commands and test ownership, use
> [verification](VERIFICATION.md) and [the contributor guide](../CONTRIBUTING.md).

Scope: supplier evidence collection, controlled uploads, invitation delivery, review history, explicit inventory incorporation/reversal, and README fork/version corrections.

## Published repository provenance and hosted CI

- **PCAF baseline:** [`e8259d4369e93ac653e925c2a2854efab8427f8a`](https://github.com/adamElkasabi/openscope/commit/e8259d4369e93ac653e925c2a2854efab8427f8a).
- **Published supplier milestone:** [`1ca96de92d091685df0dc3632dba4a26a8c0d9ba`](https://github.com/adamElkasabi/openscope/commit/1ca96de92d091685df0dc3632dba4a26a8c0d9ba) on `main`.
- **Hosted CI evidence for that supplier commit:** [CI run #5, attempt 1](https://github.com/adamElkasabi/openscope/actions/runs/48977041977), completed with conclusion **success**. All seven jobs succeeded: Python 3.11/3.12/3.13, web, PostgreSQL isolation, Playwright end-to-end, and Docker.

These links use commits that resolve in the published repository. The original delivery used local commits and patch/archive artifacts; their commit IDs were not the repository's published IDs. Comparing Git tree objects confirms identical baseline and supplier file trees between the local delivery and the corresponding published snapshots. This is a provenance correction, not a new implementation or a claim that the assistant performed the push.

The CI result above is pinned to that commit/run, not a promise about the moving `main` branch or this documentation correction's future CI. The local test counts below remain a separate record; they are not inferred from hosted job success. Neither local tests nor successful hosted CI establish real SMTP delivery, production antivirus effectiveness, turnkey operations, or production readiness. **The project remains alpha.**

## Recorded local results

| Check | Result |
|---|---|
| Full backend suite, fresh process per test file | **383 passed, 0 failures, 0 errors, 0 skipped** |
| Real PostgreSQL 17.7, restricted non-owner role | **8 passed**, included above |
| Focused supplier lifecycle/security/migration/calculation tests | **32 passed**, included above |
| Angular production build | Passed, Node 22, single worker / 650 MiB heap |
| Angular unit tests | **13 passed** |
| Standard Chromium/mobile browser suite | **27 passed** |
| Authenticated browser suite | **4 passed**, including supplier upload → scan → review → preview → apply → reversal |
| Accessibility on supplier pages | axe WCAG 2A/AA, WCAG 2.1 AA and best-practice checks passed on portal form and buyer preview states |
| Ruff | Passed across repository |
| Strict mypy | Passed, 50 source files |
| TypeScript application check and regenerated OpenAPI types | Passed |
| Factor provenance manifest audit | Passed: 6 datasets, 9,363 factors |
| Wheel | Built `openscope-0.14.0-py3-none-any.whl` using `pip wheel --no-deps --no-build-isolation` |
| Patch whitespace | `git diff --check` passed |

Machine-readable backend result: supplier_test_results.json (local artifact: `audit/supplier_test_results.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)). It records every test file and skip/failure count. Existing identity/PCAF/calculation regressions were run, not replaced by only new supplier tests. The constrained 2 GiB verification host needs backend and browser suites run **sequentially**: one concurrent repeat stalled under memory pressure, was stopped, then the authenticated browser suite was rerun alone. Acceptance counts refer to completed clean runs, not that interrupted repeat.

## Explicit pass/fail gates

| Gate | Required outcome / evidence |
|---|---|
| Fork metadata | README runtime/package version all `0.14.0`; fork CI/repository/deployment links use `adamElkasabi/openscope`; obsolete live-demo promotion removed; original MIT copyright and attribution retained. Automated README contract test passes. |
| Request identity | Invalid, missing, expired/revoked or rotated bearer cannot read/submit/download; foreign workspace cannot list evidence/history; foreign supplier capability cannot download another request's document. Existing and new API tests pass. |
| Tenant defense in depth | All five new tables hidden by raw SQL from another tenant. Composite supplier-parent FK rejects a forged cross-tenant event. Runtime role cannot update/delete events or inventory links. Existing startup/RLS tests plus supplier PostgreSQL tests pass. |
| Controlled parsing/upload | Path/type mismatch, executable, HTML/SVG, disguised PDF, binary/empty/oversize text rejected. Chunked oversized body rejected before multipart parsing; request count/byte and tenant-byte quotas enforced. PostgreSQL concurrent uploads result in one 201 and one 409, with correct retained bytes. |
| Quarantine/integrity | Uploaded plaintext not in ciphertext; content has SHA-256; downloads and submission attachment fail until clean. Deterministic scanner process exit 1 rejects; timeout/missing config fail closed. Successful clean private text/PDF attachment downloads have no-store, attachment, nosniff and sandbox headers. |
| Delivery | Manual mode has no SMTP delivery; encrypted invitation body queued; deterministic fake SMTP uses STARTTLS; delivered/failed events retained; rotation invalidates old bearer; revoke cancels old queued mail; failed transport remains retryable. No raw bearer appears in history. |
| Review history | Revisions preserve old values and reviewer identity; modern review without revision/version rejected; stale review rejected; ORM mutation of an event rejected; surviving legacy history backfilled once with explicit uncertainty, not fabricated earlier versions. |
| Approval separation | Accepted revision alone changes no inventory. Missing evidence, legacy period, mismatched GWP, invalid share/category, wrong replacement IDs or changed preview fail. |
| Independent arithmetic | Synthetic prior estimate: 10 kg × 5 kgCO2e/kg = 50 kg = 0.05 t. Supplier `(100 + 20) × 0.1 = 12 t`; market + upstream case `(100 + 10 + 500) × 0.1 = 61 t`. Selected Scope 2 used exactly once. Aggregate CO2e never silently rebased. Fixed quality score 3 despite supplier assurance claim; method is honestly `estimated`, not product-level supplier-specific. |
| Incorporation atomicity | Preview leaves source unchanged; apply creates a distinct inventory snapshot and exact buyer Scope 3 line (12,000 kg); original totals retained. Duplicate request allocation and stale preview rejected. Real PostgreSQL simultaneous applies produce one 201 and one 409, one active allocation/event. |
| Reversal | Creates another inventory, restores prior estimate, retains incorporated snapshot and immutable audit; duplicate reversal rejected; source/generated lineage inventories cannot be deleted through the API. |
| Usable UI | Browser exercises private upload/scan refresh/attachment/download, named review, input preview, explicit apply and reversal; portal strips fragment from address bar; buyer and supplier pages pass the exercised accessibility checks. |

A failing automated gate blocks this milestone's local acceptance. Operator-only production gates below remain separate and must **not** be inferred from these tests.

## Independent references and honest coverage

- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) informed the allowlist, MIME/signature/content checks, generated storage names, bounded uploads, authorization, private storage and malware scanning. Signature validation is not semantic PDF validation or a substitute for antivirus/CDR.
- [GHG Protocol Scope 3 Calculation Guidance, Category 1](https://ghgprotocol.org/sites/default/files/2022-12/Chapter1.pdf) distinguishes product-level cradle-to-gate supplier-specific data from the hybrid approach's allocated supplier Scope 1/2 plus upstream gap-filling, and warns that allocation adds uncertainty. Consequently this milestone labels its annual company allocation **estimated**, requires an upstream note, and does not assert product-footprint completeness or automatically improve quality on an assurance checkbox.
- [Operational limits and accounting equation](SUPPLIER_ENGAGEMENT.md) are part of the acceptance contract, not optional marketing caveats. PCAF coverage remains the original seven of the current ten asset classes; partial ESRS XBRL remains not filing-compliant. Expanded XBRL was the next ordered milestone at supplier acceptance; its subsequent scope and results are recorded separately in [XBRL verification](XBRL_VERIFICATION.md).

## Reproduce

Backend (PostgreSQL owner URL must point at an **isolated test** database; the test creates/drops random schemas and roles):

```sh
export OPENSCOPE_TEST_POSTGRES_OWNER='postgresql+psycopg://OWNER@HOST/ISOLATED_TEST_DATABASE'
python scripts/verify_backend.py --report docs/audit/supplier_test_results.json
ruff check .
mypy src
python scripts/audit_factors.py --check
python -m pip wheel . --no-deps --no-build-isolation -w /tmp/openscope-wheels
```

Frontend, **after backend processes finish**, with Node 22 and dependencies installed:

```sh
cd web
NG_BUILD_MAX_WORKERS=1 node --max-old-space-size=650 node_modules/@angular/cli/bin/ng.js build
node node_modules/typescript/bin/tsc --noEmit -p tsconfig.app.json
NG_BUILD_MAX_WORKERS=1 node --max-old-space-size=650 node_modules/@angular/cli/bin/ng.js test --watch=false
node node_modules/@playwright/test/cli.js test
E2E_MODE=workspace npx playwright test
```

The authenticated fixture deliberately disables email-verification/MFA requirements for test accounts, uses a throwaway known encryption key, and writes a fake scanner returning clean. It is not deployment configuration. Backend tests additionally exercise rejected and timeout outcomes with a deterministic external process/timeout stub. SMTP tests use a fake transport, not an external mailbox. Existing MFA browser tests still enroll and validate a real TOTP flow.

## Production go-live gates — not verified here

1. Install real maintained antivirus/signatures; validate malware detection, errors, timeouts, OS isolation, temporary storage encryption and worker scheduling. No real ClamAV deployment or CDR validation was performed.
2. Configure real SMTP/HTTPS and independently verify accepted mail reaches intended mailboxes; sender authentication, bounce monitoring and operational retries remain deployment responsibilities.
3. Exercise owner-to-runtime migration, backup/restore and stable-key recovery against your production-shaped dataset; define retention/erasure and backup deletion obligations. Test fixture migration and legacy SQLite backfill are not a production migration rehearsal.
4. Review tenant provisioning, MFA, firewall/rate/connection/body/time limits, dependency vulnerability management, logging redaction and secrets management. This is not a penetration test.
5. Have an appropriate reviewer establish allocation suitability, product/upstream boundaries and double-count reconciliation. Request-level deduplication is not semantic supplier deduplication, a full hybrid model, or independent accounting assurance.

The supplier milestone is published and has the successful hosted CI evidence linked above. Those facts do not close the production go-live gates. Broader versioned inventory-XBRL mapping/validation is now documented separately in [XBRL verification](XBRL_VERIFICATION.md); operational automation and a polished supplier allocation interface remain limitations, not delivered enterprise capabilities.
