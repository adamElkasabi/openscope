# Step 12c — native feature routes, dependencies and composition

This is the independent **12c** gate after accepted configuration/middleware 12b.
Step 12's transport/configuration/router assembly moves are complete when this
gate is green; **Step 13 deletion and consumer/importer/root closure are not**.
No schema migration, accounting method, supported accounting coverage or frontend
source change is part of this gate.

## Ownership and real consumption

| Native owner | Responsibility |
|---|---|
| `openscope/bootstrap.py` | Single application composition root: configuration, mode/database/RLS/service/demo order, state, middleware, effects, routers and optional static mount |
| `interfaces/api/app.py` | Export the actual native factory and retain lazy, uncached `app` attribute construction |
| `interfaces/api/routes/` | Eleven feature factories: metadata, factors, inventories, disclosure, pathways, classification, demo, identity, PCAF, XBRL and suppliers/portal |
| `interfaces/api/dependencies.py` | Per-app tenant session generator, bounded upload reader and supplier-capability dependency; explicit effect bindings |
| `interfaces/api/workspace_contract.py` | Structural contract for the 17 existing workspace facade methods actually consumed by HTTP; no second implementation |
| `interfaces/api/error_mapping.py` | Four global exception handlers and original identity/supplier/allocation HTTP translations and bridge translations |
| `interfaces/api/static.py` | Original resolved-path containment and SPA fallback |

The old `api/app.py` is now only an import/lazy-entry bridge. The real factory
registers all **68 operations / 67 handler functions from native feature modules**,
not old route factories. Old auth/supplier/extension `router` functions are bounded
compatibility composition delegates without endpoint bodies. Tests replace those
three old factories with raising sentinels and prove the real app still builds with
native handlers, one shared per-app ordinary session dependency and one separate
shared portal dependency.

Routes adapt HTTP commands/projections and delegate existing use cases/facade
operations; they do not create engines, concrete repositories, snapshot stores,
read files/templates or issue SQL/commit/flush/rollback calls. PCAF's existing
caller-scoped snapshot adapter and template reader are injected at composition.
Inventory/classification listings and protected-delete effects are explicit
callbacks at the same original sequence points. Existing in-memory disclosure/
target serialization and XBRL export assembly remain their canonical owners;
transport conversion, validation/error mapping, filtering/sorting and attachments
are not silently reinterpreted as new business rules.

Native routes import no old `openscope.api`, Settings or bootstrap, including
under TYPE_CHECKING. Their cold imports create no engine and pull in no old API.
ORM Session/row types at the transport/dependency boundary are not a claim of an
ORM-free transport layer. The supplier-capability dependency retains its original
read/bind/yield session scope explicitly; it is not hidden in a route or detached
from the HTTP dependency's generator lifetime.

## Compatibility assembly deliberately remains temporary

The single root uses explicit old **effect providers** until Step 13, not old
route factories or a second root. Existing `api.service.Service` remains the
previously extracted use-case/projection facade. Existing identity/supplier
context/store/security helpers compose native repositories/use cases and preserve
old patch seams. This gate does **not** claim all root/API feedback is gone or
pretend these helpers are independently pure infrastructure. Their implementation/
consumer closure and actual old-module deletion remain Step 13 work.

- Identity hash/password, throttle/digest/clock/identity, response-cookie and
  supplier entropy/clock/file-limit/crypto/helper effects resolve at their original
  late-bound points. No new cache or eager value snapshot is introduced.
- Middleware 12b constructor bridges, Settings/protection aliases, old schema/db/
  RLS entries and the new app/error/router compatibility delegates must actually
  disappear at Step 13. No permanent shim layer is authorized.
- `Dockerfile` now targets `openscope.interfaces.api.app:app`; the OpenAPI exporter
  consumes that factory and canonical Settings. This is a source entrypoint
  migration, **not a claimed Docker build/run**. Remaining documentation/CLI/
  importer/consumer cleanup is still Step 13, with explicit import/pickle guidance.
- Old app Settings/Auth/Evidence exports remain as explicit identity aliases for
  the already gated 12b compatibility surface. There is no forged module metadata
  or replacement algorithm there.

## Preserved ordering, transactions and lifecycle

Construction remains environment/mode validation → database initialization →
authenticated RLS verification → Service construction → optional demo load in the
original session → app/state → middleware → global handlers → shared dependencies
→ identity/PCAF/XBRL/suppliers → original workspace feature order → optional SPA.
Database `initialize` retains its exact SQLite/PostgreSQL/auto-migrate expression.
Mode conflicts fail before database/service creation. Auth `/me` reads live status
configuration and database dialect when requested, not during composition.

All middleware order/security/cache/throttle/body-limit contracts from 12b remain.
The per-app upload bound is still selected once from the accepted demo/ordinary
limits and reads at most bound + 1 byte; rejection remains strict `>` with the same
413 detail. Ordinary sessions bind `request.state.tenant_id`, yield the **same**
session and close at the original dependency-teardown point. No automatic commit,
new rollback policy, transaction retry, new tenant bind or detached ORM copy appears.

The portal dependency keeps exact authorization/token checks, IP-before-token
throttles and short circuits, repeated token hashing, session open/capability read,
tenant bind, request/status/expiry checks and yield **inside** that scope. Its
callbacks preserve the live original clock/security seams. Existing evidence
quota/encryption/scanning/persistence behavior is not moved into routes.

No startup/shutdown hooks, engine disposal behavior, session dependency cache or
scope setting, lifespan handler or lazy singleton is newly added. Accessing either
ASGI entry's `app` attribute still constructs a fresh instance every time; plain
imports and unknown attributes do not build one. Pre-existing test resource/cache
cleanup remains explicit Step 15 debt, not silently fixed by altering production
lifecycle in a structural move.

## Before-edit references and independent checks

The immutable **51-reference** fixture was captured on source-pristine accepted
12b `635d38dd069e4a679af4cbe55edd1770dc0e05ce` before production edits, and passed
on Python 3.11.18, 3.12.16 and 3.13.18. All final captures have decompressed SHA-256
`6e912e49b3882a351b2b5e5cf40481f9751c2fe3bbd6efa535061c5ed207d2d8`.
It includes full OpenAPI, the ordered 68-operation/dependency graph and 49 actual
HTTP/error/static scenarios. See its adjacent provenance document for narrow
nondeterminism normalization and pre-edit probe corrections. Never update expected
values from moved code. Independent pristine archives run the same references too.

New tests are already mirrored into their native owners:

- **51** frozen routing/composition references.
- **29** architecture/negative/cold/consumed-owner/dependency-sharing checks.
- **23** native session/upload/portal/lazy-entry/database-initialization/mode tests.

The independent preservation audit compares all **67 complete handler functions**
and non-handler helpers against accepted 12b, including decorators, defaults,
signatures and bodies, allowing only explicit effect substitutions. The private
`xbrl_disclosure` helper narrows its truthful return annotation from `Any` to
`Disclosure`; this is not an endpoint/schema change. It also compares exact
session/upload/portal sequencing, all error maps/handlers, SPA policy, construction
through middleware and untouched old helper algorithms. **605 other baseline
files remain byte-identical**.

No existing behavioral test or frozen fixture is changed. Two architecture tests
receive exact bounded updates: the supplier guard inspects the new handler owner
with every assertion retained, and the DTO-consumer guard admits **only the exact
`bootstrap.py` composition file** in addition to API/interfaces. Domain/application
feedback remains forbidden. A strict full D/ANN gate applies to native routing,
dependencies, mappings, static owner, contract, ASGI entry and root without ignores.
Handler docstrings are not invented at the expense of changed OpenAPI descriptions.

## Verification and remaining gates

Complete supported-Python suites retain single-process session semantics, real
restricted-role PostgreSQL checks, all existing workflow references, strict lint/
format/types/docs, factor/resource audits, frontend format/types/unit/build/both
browser projects, byte-identical generated OpenAPI/TypeScript, installed-wheel
prior/new references/cold checks, and exact-tree patch/bundle reconstruction.
Observed final results, warnings and any failed preliminary attempts belong in the
delivery report/evidence; no hosted CI/push/deploy/live-service claim follows from
local checks. Raw logs/JUnit/scripts/result dumps remain ignored local or external
artifacts, never tracked run output. Intentional frozen synthetic fixtures are source.

Next is separately gated **Step 13**: actual compatibility/module deletion,
remaining facade/adapter/consumer/importer/CLI/root-import closure and deliberate
public import/pickle guidance, not just writing more aliases. Step 14 frontend
ownership and Step 15 mixed-test/harness/lifecycle closure remain mandatory.
