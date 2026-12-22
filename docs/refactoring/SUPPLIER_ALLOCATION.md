# Supplier 10a — allocation policy

This separately gated policy extraction follows accepted identity 9c commit
`4ba4ff50ce16d2a1d11ce8c4614be25be99b4fa7`. It introduces no new allocation method,
reporting coverage, schema, profile, runtime download or supplier workflow.

## Owners and direction

| Concern | Owner after 10a |
|---|---|
| Stale-lineage decision, current-submission eligibility, annual period/GWP/evidence checks, replacement guards, allocation arithmetic and trace | `suppliers/domain/allocation.py` |
| Existing stable JSON hashing implementation | `suppliers/domain/allocation.py`; narrow old API wrapper preserves its signature/import/pickle entry |
| Failure categories and computed plan wrapper | `suppliers/domain/models.py` |
| Minimal read-only views actually consumed by those policies | `suppliers/domain/ports.py` |
| Existing Allocation/Apply/Reverse validation and DTO schemas | Still `api/supplier_inventory.py`; final transport ownership is Step 12 |
| Inventory/lineage/submission reads, snapshot copying, preview-token payload binding and response projection | Still the temporary `api/supplier_inventory.py` bridge |
| Policy failure → existing HTTP mapping | Temporary `api/supplier_errors.py` |
| Submission/review, apply/reverse, tenant/transaction orchestration and history writes | Existing API owners, unchanged; 10b and Steps 11/12 remain pending |
| Evidence encryption/upload/scanner/outbox mechanics | Existing owners; 10c remains pending |

Policy imports only Python value utilities, canonical accounting ActivityRecord/
EmissionResult values and its own models/ports. It imports no API, FastAPI,
SQLAlchemy, service, concrete Settings, file/network adapter or ambient clock.

Ports expose existing **already validated** values. They do not add new validators,
repository operations, serializers or network abstractions. Supported category/share/
basis validation still occurs through the unchanged Allocation DTO. The frozen
AllocationPlan wrapper prevents rebinding its fields, but its nested JSON retains
its existing working representation; it is **not** a deeply immutable approved or
persisted snapshot. Policies do not mutate supplied inventory lines or metadata.

## Preserve staged reads, not just final totals

The bridge deliberately keeps the original ordering:

1. Fetch the tenant-visible inventory, resolve lineage/state and reject stale heads.
2. Check reporting year and current acceptance **before loading the submission**.
3. Load the submission; check request/kind, explicit full-year period, matching GWP,
   clean attached evidence, existing active allocation and unique replacements.
4. Only then copy/load inventory line snapshots and compute a plan.
5. Only after the calculation succeeds, serialize the original Allocation input and
   hash its complete payload together with the same inventory snapshots, request
   version, lineage-state version and ordered evidence ID/hash/version tuples.
6. Project the same preview fields and warnings at the API seam.

The two pure eligibility stages are intentional. Loading all ORM objects eagerly
before one large policy call would change read/validation precedence. No session,
lock, commit, rollback, ORM version guard or tenant binding moved into the policy.
`save_snapshot` and `snapshots` retain their original implementation. The entire
supplier engagement module, including compare-digest token checking, apply/reverse,
copy-on-write history and commit points, remains byte-identical.

## Existing accounting limits remain explicit

- Only reviewed/current submissions and matching full calendar years are supported;
  no implicit period prorating or aggregate GWP rebasing.
- Existing Scope 3 category 1/2 DTO support and allocation share bounds are unchanged.
- Annual amount remains supplier Scope 1 plus the explicitly selected Scope 2 basis,
  plus supplier Scope 3 **only** when selected. Missing is not silently zero.
- The original multiplication/evaluation order and tonnes → kilograms conversion
  remain. Replacement/delta calculations and line ordering remain exact.
- Replacement lines must match this supplier's normalized name, Scope 3 and category;
  incorporated lines must be reversed, not replaced. Duplicate activities and active
  request allocations retain their original rejection behavior.
- Trace/warnings still describe a company-level allocated estimate, **not** a product
  footprint or complete hybrid calculation. Assurance does not automatically upgrade
  quality: the existing score remains 3. Evidence hashes/provenance remain visible.
- Preview remains read-only; application and reversal still create new snapshots.
  No historical result, unrelated error evidence or allocation history is rewritten.

## Tests, references and layout

The intentional frozen fixture
`tests/integration/contracts/fixtures/supplier-allocation-before.json.gz` was captured
**before production edits**, using pristine 9c production under Python 3.11/3.12/3.13.
All three decompressed captures are identical. SHA-256:

`08ffc054f23f2a001106b08b6742a6096ff8ef1db57a85794583c23287c1c35a`.

It covers 78 cases (39 complete successful previews and 39 rejections), including
exact activity/result/trace/warnings/token contents, decimal arithmetic, selected
Scope 2/3 and zero/null behavior, evidence ordering/version stamps, stale heads,
replacement safeguards, malformed historical values, rejection/read precedence and
unchanged inputs. Metadata adds three DTO schemas, five public signatures, four
stable hashes and a genuine historical stable-hash function pickle. These make
91 frozen contract checks. No random IDs, customer data, database or network are
needed by this synthetic boundary probe.

The same 91 checks also run against an independent pristine reconstruction of 9c,
without editing its production code. Existing independent real-HTTP allocation
assertions remain intact, and native unit tests use separate plain-value references.
The architecture suite enforces approved package owners, inward imports, cold
imports without API/HTTP/ORM/adapters and delegation instead of copied policy.

Five original allocation test functions (13 parametrized cases) now live in
`tests/integration/suppliers/test_supplier_allocation_http.py`, with function bodies,
signatures and decorators unchanged. Eight shared synthetic HTTP helpers now live
in `tests/support_suppliers.py`; PostgreSQL tests import that support module rather
than another test module. Original non-allocation supplier tests remain in the flat
file for later 10b/10c moves. This is **not** Step 15 mixed-test closure.

After the shared-builder move, fixtures explicitly release the existing framework
classification resources at teardown: the old root autouse detector no longer sees
a directly imported `create_app` in these test modules. This preserves cleanup
without changing production behavior or hiding test assertions.

Raw logs/JUnit/verification JSON and independent preservation scripts remain in
ignored `.cache/verification/supplier-allocation/` and the separate evidence archive,
not tracked source. CI expands its existing strict docstring/annotation scope to the
new supplier package and the narrow HTTP error bridge.

## Remaining gates

10a does **not** complete 10b submission/review/application orchestration or 10c
concrete supplier evidence/outbox/scanner adapters. Canonical persistence/RLS/service
ownership remains Step 11, final API/configuration/composition Step 12, actual
compatibility-module deletion Step 13, frontend ownership Step 14 and mixed-test/
harness closure Step 15. Temporary bridges must migrate and be deleted rather than
become permanent architecture.

See the delivery report for actual matrix/wheel/browser results and limitations.
No hosted CI, push, deployment, Docker, live SMTP, real antivirus certification or
live Arelle rerun is implied by this bounded local refactor.

## Completed local gate

Full single-process pytest runs, not per-file shards:

| Python | Tests passed | Real PostgreSQL cases | Duration |
|---|---:|---:|---:|
| 3.11.18 | 3,649 | 11 | 218.27 s |
| 3.12.16 | 3,649 | 11 | 212.01 s |
| 3.13.18 | 3,649 | 11 | 212.43 s |

All three JUnit results have zero failures, errors and skips. Existing PostgreSQL
supplier concurrency/tenant/append-only-history checks ran, not just SQLite probes.
Python 3.13 reported 83 summary warnings, including SQLite resource warnings;
unsuppressed shutdown warnings can also appear outside the summary. This is not a
warning-free claim or an unrelated resource/transaction-lifecycle repair.

Ruff lint/format and the expanded existing strict docstring/annotation scopes passed;
mypy passed for 302 source/test files. Fresh installed-wheel checks passed on all
three interpreters, including earlier identity/reporting/resource contracts, 172
installed Python sources byte-identical and five cold supplier-policy imports.
The 91 frozen contracts also passed against pristine reconstructed 9c production
on each interpreter. Independent inverse-AST/source verification passed 36 checks,
including all original supplier test bodies/decorators and staged allocation/read/
token behavior; 482 other original files remain byte-identical.

There are 136 new executed checks: 91 frozen contracts, 13 native policy units,
28 architecture checks and four HTTP error-bridge checks. The 13 relocated original
allocation cases are retained tests, not counted as new coverage.

OpenAPI and generated TypeScript are byte-identical. Frontend formatting/types,
Angular build and 13 unit tests passed; Playwright passed all 27 public and all five
workspace cases. Factor audit passed six manifests and 9,363 factors.

**Next: separately gated 10b — supplier submission/review application use cases.**
No 10c adapter move, canonical persistence/API closure or Step 13/15 completion is
claimed by these results.
