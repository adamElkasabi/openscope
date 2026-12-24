# Broader inventory-XBRL acceptance — v0.15.0

> **Milestone history:** the counts and original paths below describe that increment,
> not the current tree. For current acceptance commands and test ownership, use
> [verification](VERIFICATION.md) and [the contributor guide](../CONTRIBUTING.md).

This increment implements the scoped [plan and pass/fail gates](XBRL_PLAN.md). Published baseline: supplier milestone [`1ca96de92d091685df0dc3632dba4a26a8c0d9ba`](https://github.com/adamElkasabi/openscope/commit/1ca96de92d091685df0dc3632dba4a26a8c0d9ba); the subsequent supplier documentation correction is retained. These are the original milestone verification results, not the older supplier CI result. A subsequent fetch confirmed published main `2991fc7` has the same tree as local milestone `75cba79`; hosted CI for that XBRL commit was not inspected here.

**Corrective follow-up:** this original 105-fact synthetic gate did not cover incomplete energy-source mixes. See [energy completeness correction and verification](ENERGY_COMPLETENESS_VERIFICATION.md) for the defect, source-value withholding policy and newer regressions. The original results below do not establish correctness of that previously untested boundary.

## Recorded results

| Gate | Result |
|---|---|
| Full backend regression, fresh process per file | **416 passed, 0 failures, 0 errors, 0 skipped** |
| Real restricted-role PostgreSQL tests | **8 passed**, included above |
| New XBRL-focused tests | **33 passed**, included above; 7 pre-existing library tests and 8 workspace tests also pass |
| Independent official-taxonomy validation | **105 synthetic facts / 35 metric mappings / 20 numeric concepts; no errors or warnings** |
| Independent negative control | Broken unit reference rejected with `xbrl.4.6.2:numericUnit` |
| Independent processor | **Arelle 2.48.1**, official DTS + dimensions + UTR; formula evaluation explicitly disabled |
| Cache reproducibility | Explicit online preparation of a fresh dependency cache, then offline positive/negative validation; repeat-run XML logs reset rather than appended |
| Angular production build | Passed, Node 22, single worker / 650 MiB heap |
| Angular unit tests | **13 passed** |
| Standard desktop/mobile Playwright suite | **27 passed** |
| Authenticated Playwright suite | **5 passed**, including new XBRL version/coverage/validation/download/stale-input flow and existing supplier/PCAF/MFA flows |
| Accessibility / narrow viewport | axe WCAG 2A/AA + WCAG 2.1 AA/best-practice checks on the XBRL review state; 390px viewport overflow check passed |
| Ruff / format | Passed repository-wide |
| Strict mypy | Passed, 51 source files |
| TypeScript / formatting / generated API types | Passed; OpenAPI and TypeScript schema regenerated |
| Factor provenance audit | Passed: 6 datasets, 9,363 factors |
| Wheel | Built `openscope-0.15.0-py3-none-any.whl` |

Backend per-file counts: xbrl_test_results.json (local artifact: `audit/xbrl_test_results.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)).
Independent evidence, hashes and limitations: xbrl_external_validation.json (local artifact: `audit/xbrl_external_validation.json`; see [evidence policy](refactoring/EVIDENCE_POLICY.md)).
Synthetic source: [xbrl_validation_fixture.json](../examples/xbrl_validation_fixture.json). No real supplier/customer data was used in independent processor validation.

The test count is local evidence, not an estimate inferred from CI job status. Full regressions include identity, supplier uploads/delivery/incorporation, PCAF, factor/calculation and disclosure cases. Tests are run sequentially with memory-intensive browser/build/processor steps on the constrained host. A cold production build initially exceeded the tool's waiting window but the existing process completed successfully; it was not counted as a completed build until its completion log was checked.

## Acceptance details

### Official concepts, dimensions and version controls — PASS

The pinned package SHA-256 is `f9dab98514dbb27b53f6bf94cb1980920e6029d5d21963677954275c217850b3`. The independent script checks concrete/nonabstract duration concepts and official item types for all mappings, checks dimension/member symbols, and records core-schema/E1-5/E1-6 linkbase hashes. The UTR snapshot hash is independently pinned. Arelle then validates the actual dimensional relationships and units, not just symbol existence.

Only `esrs-set1-2024` is supported. Tests reject the revised-2026 draft ID, arbitrary schema URL, empty/unknown version IDs and unsafe entity schemes. No runtime taxonomy fetch or automatic period-based substitution is introduced.

### Known independent values and contexts — PASS

- Scope 1 = 100, Scope 2 location = 20, Scope 2 market = 10, Scope 3 = 120. Totals are **240 location** and **230 market**, never 250 from adding both Scope 2 bases.
- Categories 1–15 contain respectively 1–15 tCO2e, summing independently to **120**. All fifteen official category members are present with current/prior/baseline contexts.
- Fossil = 60, nuclear = 10, renewable = 30 MWh, giving **100 MWh** and a **0.30** renewable pure fraction. ETS share **25% → 0.25**.
- GHG intensity **240 tCO2e per million EUR → 0.000240000 tCO2e/EUR**; market intensity similarly **0.000230000**. Divided unit denominator is `iso4217:EUR`, not an unscaled “per million” unit.
- 35 metric rows × three available periods = **105 facts** in the independent fixture. Current/prior/base values in this synthetic fixture are intentionally equal so arithmetic stays simple across periods.
- Prior/base sharing a year does not discard baseline semantics. Base contexts carry `BaselineYearMember`; base-only categories remain in disclosure rows. Conflicting same-year source values still block this profile.

Missing facts are omitted; supplied zero remains a fact. Nonfinite/negative quantities, out-of-range percentages, invalid periods, missing/unsupported currency for populated intensity, source-unit mismatches, duplicate source keys and emissions-total inconsistency are rejected. Existing disclosure blockers also block export.

### Structural errors and independent negative control — PASS

Built-in tests corrupt unit references, unit measures, decimals, category members, periods, schema references and namespace bindings. Unsafe/oversized/malformed XML is rejected without external entity resolution. Tests inspect the source/coverage/validation/manifest ZIP content and check that the XML digest exactly matches its validation record.

The separate Arelle negative control changes a real numeric fact's unit reference to a missing ID. Its structured error is captured; an exit code of zero alone would not make validation successful. A positive result requires completed validation with no errors **and no warnings**. Final positive/negative runs use offline mode; missing dependencies cannot silently become a pass.

### Coverage honesty and protected workflows — PASS

Coverage reports mapped, populated and unmapped **application rows**, explicitly not all ESRS requirements. It names unsupported/missing data rather than inventing extension tags or zeroes. Biogenic aggregate, fossil-fuel aggregate, undetermined source mix and high-climate-impact-sector energy intensity remain deliberately unmapped. Runtime reports state supported-subset validation only, independent processor not run in the request, formula completeness not evaluated and filing compliance false.

API tests verify current/prior/base foreign inventory access is denied across coverage, validation, XML and ZIP routes. Query validation, unsupported pins, identical coverage/validation/export inputs, correct private download headers and exact instance digest are covered. The browser checks named fields, validation failure, stale-input download disabling, mapping/coverage explanations, category/baseline dimensions and currency units in downloaded XML, plus evidence-bundle download.

## Reproduce

Backend, against an **isolated** PostgreSQL database where the test owner may create/drop test schemas and roles:

```sh
export OPENSCOPE_TEST_POSTGRES_OWNER='postgresql+psycopg://OWNER@HOST/ISOLATED_TEST_DATABASE'
python scripts/verify_backend.py --report .cache/verification/xbrl_test_results.json
ruff check .
ruff format --check .
mypy src
python scripts/audit_factors.py --check
```

Frontend, with Node 22 and dependencies installed, after memory-heavy backend/processor work finishes:

```sh
cd web
NG_BUILD_MAX_WORKERS=1 node --max-old-space-size=650 node_modules/@angular/cli/bin/ng.js build
node node_modules/typescript/bin/tsc --noEmit -p tsconfig.app.json
NG_BUILD_MAX_WORKERS=1 node --max-old-space-size=650 node_modules/@angular/cli/bin/ng.js test --watch=false
node node_modules/@playwright/test/cli.js test
E2E_MODE=workspace npx playwright test
```

For independent Arelle/package/UTR/cache steps, see [XBRL controls](XBRL_CONTROLS.md#reproduce-independent-validation). The new `xbrl-validation` CI job performs controlled acquisition/preparation, verifies pinned package/UTR hashes, repeats the gate offline and publishes the report. Hosted success must be established for the actual pushed commit; it is not claimed by this local report.

## Not established by these results

- Full ESRS disclosure/materiality completeness or satisfaction of the taxonomy's complete formula/assertion set (`--formula none` is intentional).
- Legal applicability of Set 1 versus revised standards, national filing requirements, an ESEF/iXBRL package, issuer-extension conformance or filing acceptance.
- Complete E1-4/narrative/other-ESRS coverage, arbitrary taxonomy compatibility, arbitrary third-party XML validation or a fully vendored/hermetic DTS toolchain.
- Independent review of every exported customer report, legal entity/LEI attestation, assurance, signatures or a server-side immutable export archive.
- Turnkey production operations. Supplier SMTP/ClamAV, worker scheduling, allocation/upstream/double-count review and polished allocation UX retain their previously documented limitations.

**The project remains alpha; expanded tagging and successful technical validation are not filing compliance.**
