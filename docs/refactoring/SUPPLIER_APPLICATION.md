# Supplier 10b — application use cases

This separately gated extraction follows accepted 10a commit
`73b3199cace1c83a14bd58b3a8a5425ecfb65f21`. It introduces no supplier feature,
accounting methodology/coverage, database schema, reporting profile or new runtime
dependency/download requirement.

## Owners and bounded scope

| Concern | Owner after 10b |
|---|---|
| Invitation, rotation/cancellation, revocation, request listing/history orchestration | `suppliers/application/requests.py` |
| Portal submission, revision-aware review and portal request projection | `suppliers/application/submissions.py` |
| Reviewed allocation preview, application and reversal orchestration | `suppliers/application/incorporation.py` |
| Caller-validated inputs, failure categories, dependency bundle, consumed operations | `suppliers/application/{commands,models,ports}.py` |
| Existing allocation math/guards/trace | `suppliers/domain/`; unchanged from 10a |
| HTTP DTOs, routes, bearer parsing and remaining evidence transports | Existing API owners, temporarily wired |
| Borrowed-session SQL/service/helper operations | Temporary `api/supplier_store.py`; canonical persistence remains Step 11 |
| Live settings/crypto/clock callbacks | Temporary `api/supplier_composition.py`; final composition remains Step 12 |
| Application ↔ existing HTTP diagnostic mapping | Existing `api/supplier_errors.py`, extended without changing allocation mapping |

Application modules import no API, ORM, FastAPI, Service, concrete Settings,
crypto implementation, network/file adapter, ambient time or randomness. Validated
commands carry values and original JSON shapes, not transport models or request
objects. Frozen command wrappers are **not** deep immutable snapshots: nested JSON
and lists retain their existing working representations.

The narrow context borrows the caller's actual tenant-bound session through consumed
ports. It does not open a second unit of work, auto-commit on successful return,
introduce a new lock/reservation, or move tenant binding into a domain function.

### What is deliberately not closed here

Evidence upload/withdraw orchestration and concrete file/crypto/scanner mechanics
remain assigned to independently gated 10c. Remaining evidence downloads/listing,
portal bearer/dependency logic, DTO ownership, routers and composition still need
Steps 11/12 as applicable. The API supplier module is smaller, **not** declared a
finished thin transport. Its remaining SQL and evidence branches are tracked work,
not permanent exceptions to the target architecture.

## Effect order and compatibility

- Invitation still creates/adds/flushes the request, stages its tenant capability,
  optionally validates readiness and queues encrypted mail, stages the original
  event/version increment/flush, commits, **then** projects the response/link.
  Readiness still precedes the private-deployment mail guard. No SMTP is sent inline.
- Rotation retains cancel-old-mail → find/delete old capability → generate/hash new
  token → update expiry → stage new capability/mail → event → commit → projection.
  Revoked requests cannot be reactivated; cancellation retains `delivered_at is None`
  semantics, not a truthiness rewrite. Revocation still preserves existing snapshots.
- Submission retains editability → attached-evidence ownership/order checks → clean
  scan check → calendar-year check → timestamp/evidence metadata → append event and
  flush → update current request/revision and clear feedback → commit. Explicit
  periods and request-year-legacy submissions retain their different review rules.
- Review keeps status, displayed version, submission revision and explicit-period
  stamp checks before mutation. Audit data is still deep-copied. Actor callbacks are
  **lazy**, read at each original use point, including two independent review actor
  reads; timestamps are also read only at their original points.
- Preview still loads the current request/evidence before the existing 10a prepare
  boundary. Apply retains constant-time token comparison before lineage/snapshot
  mutations, then snapshot/event/state/link effects and the original commit point.
  Reverse retains active-event and safe-restoration checks before any new snapshot.
- The borrowed-session bridge keeps the original SQL ordering, constructors, legacy
  helper calls, event/request versioning, analytics/error preservation and snapshot
  flush behavior. Queries that originally streamed still stream; post-commit
  projection/refresh stays post-commit.

The interface adapts already validated DTO values into commands. The temporary
allocation bridge reconstructs the existing Allocation DTO from the same validated
JSON payload; it does not implement another allocation rule or new validation
policy. Pure application code has no `model_dump`/`model_validate` dependency.

Existing helper functions and DTO signatures remain available. Explicit temporary
imports preserve the callback paths used by the composition bridge. The bridge
resolves the supplied live legacy module, rather than taking stale function/config
snapshots or importing the API from application code. Existing clock, actor, helper,
security, evidence-limit and SMTP patch seams remain live. Unknown HTTP/runtime/SQL
failures are not broadly reclassified as business rejections.

These bridges are not final architecture. Steps 11/12 must move canonical persistence
and transport/composition owners. Step 13 must migrate remaining consumers and
**delete** superseded legacy entry modules/shims; it must not retain them forever.

## Transaction failures are not all equivalent

Original commit boundaries remain explicit in use cases. The interface/session
owner still closes an unsuccessful transaction, rolling back uncommitted effects.
Real SQLite-session bridge tests inject event/commit failures after request/outbox
staging, review event/version updates, and snapshot/state/link staging. They verify
that these effects roll back together.

A projection failure **after** the original commit is intentionally different:
committed request/capability/mail/event data remains durable even if response
projection then fails. The refactor does not pretend that a later exception can
undo that commit or silently move response work ahead of it.

Original real PostgreSQL concurrency/RLS/append-only-history tests remain unchanged
and run in the full matrix. No schema migration, isolation weakening or exactly-once
mail delivery claim is hidden in this application extraction.

## References and test layout

Before production edits, all three interpreters captured 18 complete synthetic
HTTP/SQLite scenarios: **171 responses**, persisted request/capability/mail/evidence/
quota/event/inventory/lineage effects, four DTO schemas and nine helper signatures.
The decompressed captures are byte-identical. Intentional frozen fixture:

`tests/integration/contracts/fixtures/supplier-application-before.json.gz`

SHA-256:
`5ccc74d126d0beae4f7521ed8295b240319c535d9637dc17c826721c41825899`.

Only generated audit/creation timestamps are normalized; annual period values,
IDs, token hashes, approval tokens, numerical results and full metadata remain.
Workflow-only password callbacks are synthetic to avoid repeated KDF cost; existing
real password/crypto contracts and integration assertions remain untouched. Genuine
Fernet is used and persisted encrypted mail/evidence is decrypted for comparison.
New workflow probes mark synthetic attachments clean during setup; they do not claim
to run a real antivirus engine. Existing scanner tests remain separately executed.

All 31 frozen checks also pass against an independent pristine reconstruction of
10a, without changing its production source. Port-level units use independent
recording fakes and explicit failure/ordering references. Real borrowed-session
failure tests complement, not replace, HTTP and PostgreSQL contracts. Architecture
checks enforce inward/cold application imports, consumed Store methods and the
absence of SQL/transaction implementations in the eleven migrated handlers.

Two original lifecycle HTTP test functions moved unchanged from the flat supplier
file to `tests/integration/suppliers/test_supplier_lifecycle_http.py`, retaining
signatures, decorators, assertions and explicit resource cleanup. Remaining flat
evidence/backfill/runtime tests still require their owning migrations and Step 15;
this is not mixed-test closure.

Raw logs/JUnit/verification dumps remain in ignored
`.cache/verification/supplier-application/` and a separate delivery evidence archive,
not tracked source. CI extends its existing strict style scope to the two consumed
API bridges; the supplier application package is covered by the existing supplier
scope.

See the delivery report for actual executed matrix/wheel/frontend/reconstruction
results. Hosted CI, push, deployment, Docker, live SMTP, real antivirus certification
and a live Arelle rerun are not implied by this local gate.

**Next: independently gated 10c — concrete supplier evidence/outbox/scanner adapters
and remaining evidence workflow ownership.** Canonical persistence/API closure,
Step 13 deletion, frontend ownership and Step 15 mixed-test/harness closure remain
required.
