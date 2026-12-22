# Persistence 11a — canonical SQLAlchemy foundations

This separately gated move follows accepted 10c commit
`e986555541dbd383b137f3fe15c41dc908fd99d4`. It introduces no accounting method,
coverage/profile, database identifier, schema migration or runtime dependency.
It is **11a**, not a claim that all Step 11 repositories/workers/service work is done.

## Owners and actual dependency direction

| Concern | Canonical owner after 11a |
|---|---|
| One declarative registry, Base/TenantOwned, all 23 existing mapped tables | `infrastructure/persistence/sqlalchemy/models.py` |
| TenantSession, ORM loader/write guards, PostgreSQL transaction-local binding | `infrastructure/persistence/sqlalchemy/sessions.py` |
| Engine/session factory, original additive initialization, legacy backfill, SQLite FK hook | `infrastructure/persistence/sqlalchemy/database.py` |
| Existing forced RLS policies, tenant-parent constraints and runtime-role verification | `infrastructure/persistence/sqlalchemy/rls.py` |
| Existing PCAF snapshot/valuation SQL adapter | `infrastructure/persistence/pcaf_snapshots.py`; now imports canonical models rather than API |
| Old `api/db.py` and `api/rls.py` | Temporary **alias-only** compatibility entry modules, to be deleted at Step 13 |

The canonical foundation modules import no API, FastAPI, runtime Settings, Service,
mail/crypto adapter or application router. Importing them creates no engine, opens
no database connection and installs no schema. SQLAlchemy mapped metadata/listener
registration is necessarily performed when its owning modules load; it happens once,
not again when the old entry modules are imported or reloaded.

The previously extracted PCAF persistence adapter no longer imports `openscope.api`.
Its savepoint, SQLite outer-transaction fence, unique reservation, loser reread,
immutable valuation comparison and snapshot save bodies are unchanged.

## Schema, session and initialization preservation

Mapped class declarations and their order, table/column identifiers, types,
nullability/defaults, primary/foreign keys, indexes, relationships/cascades and
version columns remain the originals. Base, metadata, mapper registry and model
classes are shared objects across old/new import paths, not duplicate declarations
or compatibility subclasses.

Database construction still chooses its original SQLite connect arguments, creates
the engine, registers the SQLite FK callback and constructs a TenantSession factory
with expire_on_commit=False. initialize=False still stops before schema work. The
original additive ALTER/create/copy/capability/backfill transactions remain in the
same order. No migration framework, new DDL, transaction retries, engine caching or
unrequested auto-migration behavior is introduced.

The existing session generator yields a fresh session and closes it; **it does not
commit on successful return**. Closing rolls back uncommitted work. There is no new
speculative unit-of-work interface or commit-on-exit context manager. Application
use cases retain their original explicit commit/flush boundaries and repositories
continue borrowing the actual caller's tenant-bound session.

Tenant loader criteria, bulk UPDATE/DELETE rejection, cross-tenant write guards,
append-only supplier history/lineage, immutable PCAF valuation guards and optimistic
version columns are unchanged. Authenticated identity/capability resolution remains
the binding trust boundary. This move does not claim to make arbitrary rebinding of
an already populated identity map safe; callers must still use a fresh single-tenant
session as before.

PostgreSQL after_begin/bind_tenant retain the original transaction-local
set_config(..., true) semantics. RLS install retains forced restrictive tenant
policies, permissive access policy, immutable UPDATE/DELETE policies and additive
tenant-parent constraints. Runtime verification retains the original privilege,
forced-policy and ownership rejection rules. Owner installation and non-bypass
runtime roles remain separate operations.

## Python ownership names, signatures and historical pickles

True aliases preserve class/function identity and existing call signatures, but
Python's repr of a moved class necessarily shows its new canonical qualified name.
We do **not** fake __module__, create old-owner subclasses, or mutate function
annotations/signature objects to conceal ownership.

One existing supplier frozen-signature test now uses an explicit allowlist adapter
for this qualification-only difference. It verifies aliases are the actual same
objects and replaces only the 23 known ORM class names plus Database/TenantSession
when comparing historical signature text. Parameters, order, kinds, defaults and
all other text remain checked. A separate native test verifies helper type hints
resolve the actual canonical class objects. Frozen fixtures themselves are not
rewritten. This is a documented Python diagnostic-name change, not an HTTP/DTO
contract change or a blanket normalization of arbitrary classes.

Before editing production, genuine protocol-4 pickles were captured for all 23
mapped classes and eight old function/class exports. They still load through the
old aliases to the actual canonical objects. Fresh native pickles use canonical
paths and round-trip without importing the API package. Old paths are temporary:
Step 13 must supply deliberate migration/break guidance and remove the obsolete
entry modules; this gate does not promise eternal old-import/pickle compatibility.
Persisted database JSON/accounting snapshots are not reinterpreted.

Four historical dynamic SQLAlchemy event callback definitions retain their original
Any signatures with narrowly scoped ANN401 comments. Other strict style/typing
checks remain enabled; there is no blanket lint or type-check exemption for these
modules. Public ownership/lifecycle documentation was added without changing their
executable bodies.

## Frozen references and native checks

Before production edits, Python 3.11/3.12/3.13 captured byte-identical references for:

- All 23 mapped tables, metadata/mapper relationships/versioning and SQLite/PostgreSQL DDL.
- Four initialization variants: fresh, initialize=False, legacy core and legacy identity/supplier.
- Full SQLite initialization SQL and surviving legacy rows across repeated initialization.
- Eleven tenant/session/transaction/immutability/stale-version cases.
- Ten RLS SQL/runtime-role rejection cases, ten helper signatures and 31 genuine old-path pickles.

Intentional fixture:
`tests/integration/contracts/fixtures/persistence-foundations-before.json.gz`.
Decompressed SHA-256:
`946d64d4c0204cf2fbab2b447ead884af49c15a730763a439873d9df717e9d91`.

Generated audit dates are normalized. SQLAlchemy enumerates each table's index set
in nondeterministic order; **only contiguous CREATE INDEX runs** are sorted for
comparison. Individual index DDL and every other initialization statement/parameter
remain checked, along with the final SQLite schema. This does not pretend the
original set enumeration had a stable ordering.

All 67 frozen checks also pass on every interpreter against an independent pristine
reconstruction of accepted 10c, without changing its production source. Native
reference tests cover shared registry/type identity, listener reload safety, no
auto-commit, fresh identity maps, FK enforcement, PostgreSQL binding and each of the
five existing bypass privileges. Architecture checks enforce inward/cold imports,
no import-time engines, alias-only old modules and API-free native pickle/PCAF paths.
Original real PostgreSQL isolation/concurrency/history tests remain unchanged and
run in the full matrix; fake SQL references do not replace those real-server gates.

Two original additive migration/backfill tests moved unchanged from flat workspace/
supplier files into `tests/integration/infrastructure/test_persistence_legacy.py`,
with explicit resource cleanup. Remaining flat tests are still pending their owners
and Step 15. Raw logs/JUnit/JSON stay in ignored verification storage or separate
CI/delivery artifacts, not tracked source.

## Remaining separately gated ownership

**11b completed in its own gate:** consumed canonical repositories and scanner/outbox
persistence/worker boundaries; see [PERSISTENCE_REPOSITORIES_WORKERS.md](PERSISTENCE_REPOSITORIES_WORKERS.md).
Temporary API composition facades and remaining Service SQL are not declared final
by either move.

**11c:** remaining service orchestration and persistence closure, using the accepted
transaction boundaries rather than renaming the monolithic Service as a repository.

Step 12 still owns final transport/configuration/composition. Step 13 must migrate
consumers and **actually delete** old db/RLS entry modules, root compatibility shims
and superseded aliases/bridges. Frontend ownership and Step 15 mixed-test/harness
closure remain required. No hosted CI, push, deployment, Docker, live SMTP, real
antivirus certification or live Arelle rerun is implied by local verification.
