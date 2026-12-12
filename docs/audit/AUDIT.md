> **Historical audit/identity increment at `e9bd939`.** The next PCAF engineering increment
> is now implemented: see [PCAF methodology](../PCAF_METHODOLOGY.md) and
> [verification](../PCAF_VERIFICATION.md). Open findings below describe the baseline and
> phase-1 acceptance gates; they are retained rather than silently rewritten.

# Coverage and correctness audit — identity-first increment

## Scope and order

Audited `adamElkasabi/openscope` at **c2bbe3ec6ceaab06cb8f153e444a7ff9a34d6b52**.
Its tree matched the earlier local implementation, `16e403f`. This is an engineering and
reference-case assessment, not independent GHG/PCAF/ESRS assurance or security certification.

The agreed order is: **audit/correctness → identity/isolation → PCAF completeness → supplier
workflows → broader XBRL**. This increment implements the first two stages. The later three
remain explicitly open; passing the current tests does not close those coverage gaps.

## Independent reference cases and pass/fail criteria

`tests/reference/carbon_cases.json` contains hand-calculated synthetic expected results,
not production-engine output used as an oracle:

- 2 tonnes → 2,000 kg; per-gas AR5/AR6 emissions: **7,090 / 7,142 kg**.
- 1,000 kWh at location factor 0.2 / market factor 0.01: **200 / 10 kg**, separately.
- Scope 3 spend: 10 USD × 2 kg/USD = **20 kg**.
- Market/location inventory totals: **7.172 / 7.362 tonnes**, no Scope 2 double-counting.
- PCAF: 250 / 1,000 × (80 + 20 + 400) = **125 tonnes**, tested against each of the seven
  supported denominator types. This proves the specified arithmetic, not all estimation
  options or asset-class requirements.

Gas references use absolute 1e-9 tolerance; other float cases state pytest tolerances.
NaN/Inf and invalid denominators must be rejected before persistence. Duplicate IDs must
not overwrite audit relationships. Partial dual reporting must not be labeled ready.
All 15 Scope 3 categories are tested for representability, not claimed full methodology.
Private access must be denied without required verification/MFA. Real PostgreSQL raw SQL
must remain tenant-scoped even when ORM predicates are deliberately omitted. SQLite is not
an acceptable substitute for that RLS acceptance criterion.

## Reproduced defects and treatment

| ID | Baseline finding | Treatment / evidence |
|---|---|---|
| CALC-01 | Infinite activities and NaN factors accepted | Reject non-finite models; catch calculation overflow. Independent negative cases. |
| CALC-02 | Duplicate activity IDs overwrite activity/result audit mapping | Reject duplicate IDs before calculation. Independent regression. |
| DISC-01 | Partial same-site market coverage could be reported ready | Dual-report energy mismatches/unknown comparisons now create a **blocker**, not an invented allocation. A prior fixture simulated a low factor by halving energy; it now uses equal energy and a lower factor. |
| DISC-02 | Library disclosure accepted invalid financial denominators | Reject zero/negative/non-finite revenue and invalid ETS shares. |
| XBRL-01 | Relative tolerance could hide large same-year fact conflicts | Compare actual three-decimal reported values; conflicts fail. |
| XBRL-02 | Export did not enforce inventory readiness blockers | Blocking disclosure issues now prevent XBRL generation. |
| ID-01 | Auth off, registration on by default | Authentication/verification/MFA on; registration off; explicit unsafe shared-mode opt-in. |
| ID-02 | Per-process in-memory throttling | Atomic shared database counters; restart/concurrent-engine tests. |
| ID-03 | No activation, recovery or MFA | Trusted operator bootstrap, verification/activation, encrypted transactional mail, TOTP/recovery codes, revocation and browser proof. |
| ISO-01 | Raw SQL bypasses ORM tenant filters | Forced restrictive PostgreSQL RLS, transaction-local tenant, non-owner/non-bypass runtime, real restricted-role tests. |
| ISO-02 | Child rows could reference another tenant's parent | Tenant-aware PostgreSQL foreign keys and deliberate raw-SQL rejection tests. |
| ISO-03 | Supplier portal used unscoped supplier-data reads | Minimal global capability resolver, followed by normal tenant ORM/RLS for supplier data. |

The first independent run produced **3 failures and 4 passes**, reproducing CALC-01/02
before correction. Other findings have explicit rejection/boundary regressions. Criteria
were not relaxed to hide defects; the invalid energy fixture was corrected physically.

## Factor integrity/provenance inventory — not source assurance

`factor_manifest.json` records **6 CSV files / 9,363 factors**: SHA-256 hashes, row counts,
source/URL field completeness, reference/illustrative status. Reproduce with
`python scripts/audit_factors.py --check`; dataset changes require explicit review before
`--write`. Source labels and URLs do not independently verify every published value,
edition, methodology, or redistribution permission. Illustrative factors stay illustrative.

## Coverage matrix and open gates

| Area | Current evidence | Remaining limit / next gate |
|---|---|---|
| Arithmetic | Independent synthetic gas, conversion and aggregation cases; existing regression suite | Not an exhaustive independent reconciliation of every dataset row/conversion/sector method. |
| GHG Protocol | Scopes 1/2, dual reporting/fallback, all 15 Scope 3 category representations, spend/activity and selected Category 3 derivation | Category representation is not full method coverage. Organizational boundaries, every category method, meter/period matching and supplier allocation are incomplete. |
| Scope 2 | Site fallback and energy-mismatch readiness blockers | Matching total kWh is necessary, not proof of matching meters/periods/contracts. Partial coverage is blocked, not automatically allocated. |
| PCAF | Seven supplied-emissions attribution bases, trace, quality and Scope 3 coverage | **Open:** exposure valuation/currency controls, FX provenance, asset-specific estimation options and full disclosure requirements. |
| Identity | Closed provisioning, verification, mandatory TOTP, recovery, shared counters, events, revocation | No SSO/WebAuthn, automatic key rotation, real-provider SMTP test, independent penetration test or enterprise certification. |
| Database isolation | Nine forced restrictive RLS data tables; runtime-role checks; raw SQL, pool reset and parent FK tests | Identity infrastructure is global. DB administrators and arbitrary app-code compromise remain outside the RLS boundary. SQLite has no RLS. |
| Suppliers | Manual capabilities, primary data, review/change-request flow; RLS-safe capability resolution | **Open:** supplier delivery automation, private document uploads/scanning, immutable submission/review history and controlled incorporation into inventories. Identity mail is implemented; supplier mail is not. |
| Disclosure/XBRL | Numeric tables, four 2024 E1-6 concepts, contexts/units, blocker enforcement | **Open:** broader mappings/dimensions/narratives, full taxonomy-version/filing validation. Partial tagging is not filing compliance. |

## Stage 3 — PCAF completeness acceptance criteria

First pin the standard edition and method-by-asset-class matrix. Require exposure and
denominator currencies, reporting date, valuation date/basis, origination date where
relevant, emissions period, method option and evidence provenance. Validate dates by method:
property value at origination and listed-company EVIC at reporting date are not interchangeable
and must not be forced to the same date. FX needs a dated rate and source, not silent conversion.
Each claimed estimation option needs independent cases, missing-input rejection, denominator
exceptions, sovereign boundary checks, portfolio quality and coverage evidence. Unsupported
methods must fail explicitly. Full PCAF is not claimed until the chosen edition's matrix passes.

## Stage 4 — Supplier workflow acceptance criteria

Reuse identity mail infrastructure only after supplier delivery controls exist. Document
uploads need size/type controls, private storage, hashes, quarantine/scanning and access tests.
Keep immutable submission/review history. Incorporation must allocate period/boundary/customer
share explicitly, preview totals, record approval/provenance, prevent duplicates and support
reversal/reconciliation. Acceptance alone must not silently rewrite inventories.

## Stage 5 — XBRL acceptance criteria

Keep taxonomy-version selection explicit. Map actual dimensions, contexts, units, scaling
and missing values. Reconcile every mapped fact to independent disclosure cases. Run schema,
dimensional and formula checks, with honest unmapped/missing-disclosure coverage. ESEF/iXBRL
package and legal filing compliance are separate gates, not the result of emitting more tags.

## Reproduction and evidence

See [identity setup](../IDENTITY_DEPLOYMENT.md) and [verification](../VERIFICATION.md).
Use an isolated PostgreSQL test owner URL; tests create/drop a random schema/role and must
never run against customer data. `scripts/verify_backend.py` runs every test file in a fresh
process for small-memory hosts, without changing assertions/skips; `test_results.json`
records per-file totals. Single-process runs exhausted this sandbox's memory near the end;
sharded results, not an incomplete run, are the acceptance evidence. Hosted GitHub CI and
independent security assurance are not implied.
