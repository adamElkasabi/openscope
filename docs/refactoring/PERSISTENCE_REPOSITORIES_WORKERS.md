# Gate 11b — consumed repositories and persistence workers

Base: accepted 11a `5c2dddf53cbf27ce77f66079bf97970f32afb730`.
This gate changes ownership, not the schema, accounting methods or coverage.

## Canonical consumed ownership

`infrastructure/persistence/sqlalchemy/` now owns:

- `identity.py`: the real borrowed-session identity repository and identity/workspace
  projection; user/member/login/enrollment/security-event queries, constructors,
  tenant binding, explicit flush/commit/rollback and scoped uniqueness translation.
- `identity_security.py`: atomic fixed-window upsert/cleanup, action locking and
  eligibility lookup, unused-action reads, action/outbox staging, session revocation
  and tenant-bound security audit insertion. Time is an explicit consumed Clock.
- `suppliers.py`: the real supplier and evidence repositories; request/event/evidence
  queries, request/capability/outbox/quota/state/link constructors, attachment reads,
  tenant-visible helper lookups, lineage reads, event/version/flush, deep-copy line
  snapshots and copy-on-write snapshot staging after analytics has been computed.
- `outbox.py`: CAS selection/claim, delivery boundary, retries, expired-body cleanup
  and supplier-mail audit persistence, with explicit delivery/readiness/clock/error
  dependencies. SMTP, runtime settings and HTTP are not infrastructure imports.
- `scanning.py`: tenant-bound candidate selection, row lock/recheck, committed claim,
  original versioned-row lifetime, scanner result and audit transaction. File decrypt
  and scan operations, clock, scanner path and handled exception types are injected.

These are the implementations consumed by the running application, not unused
parallel classes. Temporary API store facades inherit the native query/staging
methods themselves; architecture tests assert function-object identity. Existing
security and supplier helper entries delegate to the native SQL owners. Service's
existing inventory lookup delegates inward and retains its old missing diagnostic.

Native modules import neither API/FastAPI/Starlette, runtime Settings, monolithic
Service, SMTP, nor crypto. Each cold import is checked in an isolated interpreter
with engine creation forbidden. No import-time I/O or outward callback lookup is
hidden inside a native repository. The package namespace remains inert.

## Preserved transaction and concurrency behavior

Repositories borrow the exact session supplied by their caller. No repository adds
an implicit open/close/flush/commit, changes rollback ownership, or creates detached
copies of mutable/versioned entities. IdentityStores' existing session-scope adapter
still rolls back uncommitted work on close. Member lookup keeps its explicit tenant
predicate; original TenantSession listeners and PostgreSQL transaction-local RLS
binding remain the accepted 11a implementation.

- Mail: eligible undelivered/unexpired/unclaimed rows with attempts < 5; id order,
  default maximum 50; separate original engine.begin scopes for selection, each
  CAS/read, outcome/audit and expired cleanup. Strict comparisons and clock-read
  ordering are unchanged. Claim is 120 seconds, increments attempts and commits
  before SMTP. A lost claim still reads the row and skips delivery. Failures defer
  60 seconds; success records delivery and clears ciphertext/lease. Expired bodies
  are globally erased at the original final point. Supplier audit uses the same
  connection/transaction and PostgreSQL tenant binding as the outcome update.
  Delivery remains at least once: successful SMTP followed by audit failure cannot
  be undone externally, while database outcome/audit roll back together.
- Scanner: tenant-bound selection in its own session; quarantined/scan_error only,
  strict lease comparison, attempts < 3, creation order/default maximum 20. A fresh
  session per candidate locks and rechecks. Five-minute lease and attempt increment
  commit before decrypt/scan. The same versioned object/session remains alive across
  I/O; no detached rewrite or new CAS strategy replaces the original race behavior.
  Result/reset/audit commit together. A concurrent mutation during scan still raises
  the existing optimistic stale-version error rather than overwriting evidence.
- Owner evidence listing remains created_at-ordered, portal listing remains
  unordered, active evidence still excludes withdrawn and submission iteration
  remains unordered. Attachment query predicates, empty-ID short circuit, missing
  diagnostics and final ID ordering are retained. Quota/state versioning and
  capability staging/cancellation remain in the same transaction.
- Security action locking, strict expiry/error precedence, prior-action invalidation,
  encrypted outbox staging, tenant audit and explicit caller commit points remain.
  Native action failures use the existing application category; only API adapters
  translate to/from historical HTTP diagnostics.

Injected error tuples retain the exact historical catch boundaries at composition.
No broad catch-all is added. No actual mail or antivirus process is required by the
synthetic worker tests.

## Compatibility and deliberately remaining work

`api/identity_store.py` and `api/supplier_store.py` are **temporary composition
facades**, not native repositories. Their remaining callbacks resolve historical
helpers live. Security wrappers preserve live mail-ready/cipher/encrypt/decrypt,
clock/entropy, SMTP and supplier-mail-event patch seams. Evidence wrappers preserve
live decrypt/configured-scanner/scan seams. API helper signatures remain unchanged.
The native audit row uses concrete SQLAlchemy RowMapping rather than the old Any;
legacy helper signatures keep their original annotations. Native ownership names
are truthful; no `__module__` forgery or signature masking is introduced.

Identity action-mail composition, supplier transport projections/editability,
allocation preparation and analytics invocation remain at the temporary API seams.
The two stores are not claimed to be final composition roots. **11c is completed
in its own gate**: [SERVICE_ORCHESTRATION.md](SERVICE_ORCHESTRATION.md) closes the
workspace Service/router SQL and use cases. **12** must finish transport/configuration
and composition ownership. **13 must actually delete** superseded facades, old
entry modules, root compatibility shims and aliases after migrating consumers and
providing deliberate old-import/pickle break guidance. They are not permanent.
**15** must close mixed tests/harness ownership, including the existing shared
PostgreSQL fixture reused by the new infrastructure test rather than duplicating a
second role/schema lifecycle. No PCAF method/coverage stage is added or combined.

## Evidence and guards

Before any production edit, the accepted 11a implementation was executed on Python
3.11/3.12/3.13. All produced the same decompressed SHA-256:

`c317a557c0fd9be9dacba8a18b5b3bf4a88865d4ce4ab7fc168d5fcf88ba45c2`

Intentional source fixture:
`tests/integration/contracts/fixtures/persistence-repositories-before.json.gz`.
It freezes 34 direct repository cases (SQLite and PostgreSQL SQL/parameters,
constructors and explicit transaction operations), 30 mail cases and 16 full
evidence workflow cases using the existing independent probes. All 80 cases also
pass against an independent pristine reconstruction of accepted 11a on each Python;
the fixture was not regenerated after extraction.

Added checks: 80 frozen cases, 15 architecture cases, 19 native real-SQLite
transaction/race tests, and four real non-owner PostgreSQL worker lease/audit/RLS
cases. Existing real PostgreSQL concurrency/quota/immutability/RLS tests remain
unchanged. Frozen SQL compilation alone is not presented as PostgreSQL execution.

An external preservation audit compares original inherited method signatures,
decorators and executable AST; workers retain exact SQL/clock/transaction/effect
sequences after only explicit dependency injection and HTTP failure mapping.
Snapshot staging retains its original construction/copy/error/flush body after
analytics is supplied. The existing architecture policy-call assertion follows the
two newly-native owners without dropping assertions. All other existing tests and
fixtures remain byte-identical. Raw capture logs, JUnit, JSON audit dumps and wheel
artifacts belong in ignored local verification storage or separate delivery/CI
artifacts, never tracked source.

Full local matrix and delivery results are recorded in the accompanying milestone
report/evidence. No push, hosted CI, deployment, Docker, real SMTP delivery, real
antivirus certification or live Arelle rerun is implied.
