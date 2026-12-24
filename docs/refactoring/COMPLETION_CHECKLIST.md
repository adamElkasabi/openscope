# Refactor completion gates — no permanent mid-migration state

The accepted dependency direction and independently gated order remain in
[ADR-001](../adr/0001-target-architecture.md). Earlier milestone documents describe
their historical intermediate states; the closure below supersedes their pending
Step 13 items. Step 14 feature ownership and the separately gated Step 15 closure are implemented;
see [Step 15 closure](STEP15_CLOSURE.md) and its matching external verification report.

## Step 13: actual compatibility deletion and final composition

See [STEP13_CLOSURE.md](STEP13_CLOSURE.md) for the complete deletion/owner inventory,
explicit migration/release/pickle break, preservation audit and bounded claims.
The external delivery report records the observed full gates and exact source tree.

- [x] **13a:** native activity/results CSV and JSON serialization adapters consume
  the real implementations; root `io.py` is actually deleted, not shimmed.
  [IO_CLOSURE.md](IO_CLOSURE.md).
- [x] **13b:** native AIB/DESNZ/EEA/USEEIO local provider adapters and consumer
  migration; the entire old `importers/` package is actually deleted.
  [PROVIDER_IMPORTERS.md](PROVIDER_IMPORTERS.md).
- [x] Remaining CLI parsing/feature commands/operator entrypoint and intentional
  public convenience facade have real outward owners. Pure feature imports no
  longer transitively import dataset/file infrastructure through root initializers.
- [x] Workspace transport is composed from explicit catalog/inventory/classification/
  retention/reporting/demo handles, not a renamed Service, inheritance mixin stack,
  dynamic forwarding facade or unused port. Existing application use cases and
  native persistence remain their only policy/SQL owners.
- [x] Identity/supplier context, store/security/file/worker effects and live settings/
  callback/transaction boundaries have final native owners. Old API ModuleType/
  sys.modules feedback and reverse HTTP compatibility mappings are removed.
- [x] API/CLI/workers/public facade/scripts/examples/tests/demo/packaging/deployment
  consumers migrate to canonical owners. Existing command/wire/data behavior remains
  independently checked; deliberate native constructor/factory signatures are explicit.
- [x] **Delete**, rather than retain/deprecate, the old root errors/GWP/money/units/
  models/engine/inventory/energy/quality/pathway/targets modules; all eight old
  classification modules; PCAF v2/_v2 and disclosure/XBRL/catalog entries; loading
  registry/root CLI; and the **entire old `api/` package**, including Service,
  context/store/security/worker/error/DTO/db/RLS/Settings/protection/router/app/
  management and constructor bridges. No fake class metadata or replacement alias
  module/package is introduced.
- [x] Enumerated old paths are absent in source and fresh wheels, with negative
  imports/source guards and negative controls. The small intentional library facade,
  genuine feature packages and supported versioned PCAF history are retained.
- [x] Deliberate import/constructor/pickle break and release/version guidance are
  documented. Existing financial/accounting methods, source assets, stored DB/
  PCAF/supplier/snapshot interpretation are not changed to make old objects load.
- [x] After-deletion supported-Python, API/frontend/browser, real restricted-role
  PostgreSQL, factor/resource/applicable XBRL, strict static/docs/type, installed-wheel
  contract and exact-tree reconstruction gates are required for the final report.

This closes Step 13 only. It is not total refactor completion, publication,
hosted-CI/push/deployment proof or a claim of live provider/SMTP/antivirus certification.

## Ownership milestones and remaining acceptance

| Work | Completion / remaining gate |
|---|---|
| Accounting, factors, shared kernel, classification, planning | Native policy owners retained; their temporary old modules are now deleted |
| PCAF schemas, methods, valuation, templates and snapshots | 7a–7d and native persistence/API gates retained; v1 financial interpretation stays explicit; temporary v2/_v2 modules deleted |
| Disclosure/XBRL catalog/export/validation | 8a–8d existing coverage retained; all three old alias roots deleted; edition/mapping/filing limits remain |
| Identity | 9a–9c plus native SQL/transport/composition closure; temporary API entries actually deleted |
| Supplier workflow/evidence/incorporation | 10a–10c plus native SQL/transport/effects/composition closure; temporary API entries actually deleted |
| Persistence/RLS/workspace orchestration | 11a–11c policies/schema/transaction semantics retained; db/RLS/Service compatibility entries deleted |
| HTTP DTOs/configuration/middleware/routes/composition | 12a–12c native owners retained; temporary exports/factories/constructors deleted |
| Local I/O/provider, CLI/library and remaining compatibility closure | Step 13; final verification/handoff details in [STEP13_CLOSURE.md](STEP13_CLOSURE.md) |
| Angular feature ownership, transport/state/presentation and strict tooling | **Step 14a** shared boundaries/inventories: [ledger](FRONTEND_INVENTORIES.md); **14b factors**: [ledger](FRONTEND_FACTORS.md); **14c classification**: [ledger](FRONTEND_CLASSIFICATION.md); **14d planning**: [ledger](FRONTEND_PLANNING.md); **14e disclosure**: [ledger](FRONTEND_DISCLOSURE.md); **14f PCAF**: [ledger](FRONTEND_PCAF.md); **14g suppliers**: [ledger](FRONTEND_SUPPLIERS.md); **14h tagging**: [ledger](FRONTEND_TAGGING.md); **14i workspace**: [ledger](FRONTEND_WORKSPACE.md); planned feature-owner rows are implemented; **Step 15 closure is implemented separately below**; browser/build success alone is not acceptance |
| Mixed tests, shared harness/CI/documentation/resource/lifecycle closure | **Step 15 implemented**: [closure](STEP15_CLOSURE.md); exact acceptance rule below |

## Mixed test layout must end at Step 15

Flat tests were retained during earlier ownership/deletion milestones; their numerical,
workflow and independent correctness references are not removed or weakened to make
the tree look finished. Step 13 only updates real consumers and deliberately
retires intermediate old-shim/pickle-presence expectations. The retirement manifest
and unchanged frozen fixtures are explicit in its external evidence.

All 29 remaining flat `tests/test_*.py` are now split into mirrored
unit/integration/contract owners by actual dependency, including reference-file,
HTTP, filesystem and provider boundaries. **First
extract cross-test helper imports into small typed fixture/support modules; do not
merely relocate the same coupling.**

**Step 15 cannot pass with flat `tests/test_*.py` files remaining.** Root `conftest.py`
and intentionally shared fixture/support modules may remain. The tracked tree has none. Continue to
preserve test identity/coverage and independent correctness references, and run
full single-process suites, not just collection or sharded runs. Framework resource
ownership and lifecycle cleanup are implemented; any future warning must fail
the gate rather than be suppressed.

## Evidence hygiene remains immediate

Follow [EVIDENCE_POLICY.md](EVIDENCE_POLICY.md): concise tracked documentation and
intentional contract/provenance/import-migration fixtures only. Raw run logs/JUnit/
verification dumps and migration scripts stay in ignored local storage or external
artifacts. No raw verification-output tree is to be committed.
