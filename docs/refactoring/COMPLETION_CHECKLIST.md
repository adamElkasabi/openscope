# Refactor completion gates — no permanent mid-migration state

This is an acceptance checklist, not a claim that pending work is complete.
The accepted dependency direction and independently gated order remain in
[ADR-001](../adr/0001-target-architecture.md).

## Step 13: delete compatibility implementations and aliases

Temporary shims are not the final architecture. Step 13 must **delete** these old
source modules after their consumers have migrated, rather than merely deprecating
them again:

- `errors.py`, `gwp.py`, `money.py`, `units.py`, `models.py`, `engine.py`,
  `inventory.py`, `energy.py`, `quality.py`, `pathway.py`, `targets.py`.
- Old `classify/{models,rules,memory,review,evaluate,pipeline,llm,ledger}.py` aliases.
- Any root `pcaf_v2.py` compatibility module introduced during PCAF migration and
  later old entry modules created for disclosure/XBRL/API moves, including the
  alias-only roots `disclosure.py`, `xbrl.py` and `xbrl_catalog.py`.

Before deletion:

1. Finish the owning domain and adapter migrations. Move remaining `io.py` and
   `importers/` file/provider implementations into explicit infrastructure adapters,
   each with its own gate; do not leave them as unassigned root-level debt.
2. Migrate API/CLI/workers, public facade imports, scripts, examples, tests, demo
   launchers, packaging and deployment consumers to canonical owners.
3. Record the intentional old-import-path break and release/migration guidance.
   Preserve historical stored-data interpretation deliberately; do not silently
   reinterpret financial/accounting inputs to make old pickles or snapshots load.
4. Delete the listed compatibility modules. Verify they are absent in both the source
   tree and a fresh wheel, and add negative import/source checks so they cannot return.
5. Run all supported Python versions and the complete API/frontend/browser,
   PostgreSQL, factor/resource packaging and applicable XBRL gates after deletion.

The small intentional top-level library facade and real feature packages are not
accidental shims and are not deleted indiscriminately. No deletion is claimed now.

## Remaining large-module ownership

| Work | Completion gate |
|---|---|
| PCAF legacy/v2 schemas, valuation, methods, templates, snapshots | 7a–7d complete; retain historical versions; later shim/persistence/API closure still required; see [PCAF_ORCHESTRATION.md](PCAF_ORCHESTRATION.md) |
| Disclosure, XBRL catalog/export/validation | 8a–8d complete for existing supported functionality; all three old roots are aliases only and still require Step 13 deletion; see [DISCLOSURE_EXPORT.md](DISCLOSURE_EXPORT.md) and [editing guide](REPORTING_EDITING.md); keep edition/mapping/filing limits honest |
| Identity/API authentication and management | 9a policies, 9b application use cases and 9c concrete security/mail adapters complete; SQL worker and persistence/API bridges remain for Steps 11/12; see [IDENTITY_POLICIES.md](IDENTITY_POLICIES.md), [IDENTITY_APPLICATION.md](IDENTITY_APPLICATION.md) and [IDENTITY_ADAPTERS.md](IDENTITY_ADAPTERS.md) |
| Supplier workflow/evidence/incorporation | 10a allocation policy, 10b lifecycle/incorporation and 10c evidence/scanner extraction gated; reuse canonical 9c mail/crypto; scanner/outbox SQL and final API/composition remain Steps 11/12; see [SUPPLIER_ADAPTERS.md](SUPPLIER_ADAPTERS.md) |
| Persistence, RLS and service orchestration | 11a foundations, 11b consumed repositories/workers and 11c workspace Service orchestration/persistence gated; no hidden schema migration; see [PERSISTENCE_FOUNDATIONS.md](PERSISTENCE_FOUNDATIONS.md) [PERSISTENCE_REPOSITORIES_WORKERS.md](PERSISTENCE_REPOSITORIES_WORKERS.md) and [SERVICE_ORCHESTRATION.md](SERVICE_ORCHESTRATION.md) |
| API transport/configuration/routers/composition | 12a DTOs, 12b consumed configuration/middleware and 12c native feature routes/dependencies/composition separately gated; Step 13 actual compatibility/facade closure remains; see [HTTP_TRANSPORT_DTOS.md](HTTP_TRANSPORT_DTOS.md), [CONFIGURATION_MIDDLEWARE.md](CONFIGURATION_MIDDLEWARE.md) and [ROUTING_COMPOSITION.md](ROUTING_COMPOSITION.md) |
| Remaining importers/`io.py`, CLI/entry points and shim deletion | Step 13, independently gated substeps |
| Angular feature ownership, transport/state/presentation and strict tooling | 14a–14i |
| Test/harness/CI/documentation closure | Step 15 |

## Mixed test layout must end

Existing flat tests are retained during extraction; their references/assertions are
not deleted or weakened to make the tree look finished. Move each remaining flat
`tests/test_*.py` into the appropriate mirrored unit/integration/contract location
as its feature becomes independent. First extract cross-test helper imports into
small typed fixture/support modules; do not merely relocate the same coupling.

**Step 15 cannot pass with flat `tests/test_*.py` files remaining.** Root `conftest.py`
and intentionally shared fixture/support modules may remain. The closure gate must
check the tracked tree, preserve test identity/coverage and independent correctness
references, and run full single-process suites, not just collection or sharded runs.

## Evidence hygiene is immediate, not a final cleanup promise

Apply [EVIDENCE_POLICY.md](EVIDENCE_POLICY.md) now: concise reports/references tracked;
raw verification output in CI artifacts or ignored local folders. No further raw
run-log/JUnit/verification-dump directories are to be committed.

## Identity bridge closure is not optional

The temporary `api/identity_composition.py`, `api/identity_store.py` and
`api/identity_errors.py` support consumed 9b ports without putting HTTP/ORM/concrete
crypto in application code. Concrete security/mail implementations now live in
infrastructure (9c); the outbox SQL worker has deliberately not moved wholesale.
Canonical persistence still requires Step 11 and final transport/composition ownership
requires Step 12. Migrate these bridges to their final owners and remove superseded aliases
and entry modules at Step 13; do not treat the temporary API layout as permanent.

## Supplier bridge closure is not optional

10b/10c use consumed application ports through temporary `api/supplier_store.py` and
`api/supplier_composition.py`; application code imports neither API nor concrete
adapters. Native evidence byte/scanner implementations are now infrastructure
owners; existing 9c Fernet/SMTP adapters are reused. Scanner/outbox SQL workers,
capability auth/tenant binding and HTTP/body-limit transports are not declared
wholesale moved. Steps 11/12 must close canonical persistence and transport/
composition ownership. Step 13 must remove superseded aliases, bridges and legacy
entry modules after migrating consumers — not keep compatibility shims indefinitely.
See [SUPPLIER_ADAPTERS.md](SUPPLIER_ADAPTERS.md). Original lifecycle/evidence/mail
workflow tests moved unchanged; remaining flat runtime/backfill supplier tests still
require their owning migrations and Step 15 closure.

## Persistence compatibility deletion is still mandatory

11a makes `api/db.py` and `api/rls.py` true aliases of canonical infrastructure
objects; it does not make these old entry points permanent. Migrate remaining API,
CLI, worker, test and deployment consumers, provide deliberate old-import/pickle
migration/break guidance and **delete** these modules at Step 13. Shared mapper/
metadata identity and one-time listener registration must survive the intermediate
gates. 11b now supplies consumed native repositories/workers; 11c service closure
remains required. Temporary API store facades retain composition/patch seams, not
SQL implementations; Step 12/13 must replace and delete those facades. See
[PERSISTENCE_REPOSITORIES_WORKERS.md](PERSISTENCE_REPOSITORIES_WORKERS.md).


## Service closure does not waive final transport/composition or deletion

11c extracts consumed workspace use cases and remaining Service/router persistence;
see [SERVICE_ORCHESTRATION.md](SERVICE_ORCHESTRATION.md). The old Service is now a
temporary DTO/live configuration adapter, not a moved native monolith. Step 12 must
finish HTTP/configuration/composition ownership; Step 13 must migrate consumers and
**actually delete** Service/old API entries/root shims/aliases, including closure of
known root transitive dataset imports. Step 15 must close remaining flat tests and
shared harness ownership. No new schema migration/accounting method is introduced.


## Transport DTO aliases are not permanent compatibility

12a gives all 50 existing HTTP models consumed native owners under
`interfaces/api/schemas/`; see [HTTP_TRANSPORT_DTOS.md](HTTP_TRANSPORT_DTOS.md).
Old `api/schemas.py` and embedded DTO exports are temporary identity aliases.
Step 13 must migrate remaining import/test/entry consumers, provide deliberate
historical-pickle migration/break guidance and **delete** superseded modules and
exports. 12b configuration/middleware and 12c thin routers/composition must still
pass independently; the temporary Service is not final composition. Existing root
facade dataset import feedback remains Step 13 debt, and no remaining mixed flat
test closure is claimed before Step 15. No accounting method/coverage or schema
migration accompanies this transport extraction.


## Configuration and middleware bridges require actual deletion

12b gives Settings and request middleware actual native owners and a consumed
native authentication lookup adapter; see
[CONFIGURATION_MIDDLEWARE.md](CONFIGURATION_MIDDLEWARE.md). Historical Settings/
protection exports are identity aliases, while auth/body classes preserve only
old constructors and inherit native request handling. `api/auth.middleware_bindings`
and the file-limit callback still compose live old seams temporarily. 12c must
move final composition/dependencies and thin routers; Step 13 must migrate
remaining consumers and **delete** these constructor bridges, old settings/
protection modules and superseded exports. Historical class-pickle support is
intermediate, not permanent. Existing root dataset facade feedback and remaining
mixed flat tests still require actual Step 13/15 closure. No schema/accounting
coverage change is hidden in this gate.


## Step 12c is not a waiver of Step 13 closure

Native routes/dependencies/error/static owners and `bootstrap.create_app` now own
the real HTTP assembly; the old app/auth/extension/supplier router factories do
not contain endpoint implementations. The real app consumes the eleven native
features directly, not those historical factories. See
[ROUTING_COMPOSITION.md](ROUTING_COMPOSITION.md). Old Service and identity/supplier
context/store/security effect providers still bridge already extracted use cases
and repositories. Step 13 must close their remaining canonical implementation/
consumer/importer/CLI/root feedback and **delete** the old modules, constructor
bridges, aliases and superseded entrypoints—not simply add more compatibility
wrappers. Settings/protection/schema/db/RLS exports, app/error/router entries and
historical pickle support remain temporary. Native source Docker/OpenAPI entrypoint
migration is not a claim of running Docker. Existing mixed flat tests and framework
resource/lifecycle cleanup still require actual Step 15 closure; frontend source
ownership remains Step 14. No schema/accounting coverage work is included here.

## Step 13 progress: actual root I/O deletion, not total closure

13a migrates root CSV/JSON implementation and all six consumers to explicit native
file/serialization owners and **deletes `src/openscope/io.py`**. Source and fresh
wheel guards reject its return. See [IO_CLOSURE.md](IO_CLOSURE.md) for the deliberate
old-import/function-pickle break, unchanged data interpretation and bounded gate.
The earlier phrase "no deletion is claimed now" describes the original checklist;
this is the first recorded Step 13 actual deletion. The other enumerated shims are
**not** thereby deleted or waived. Provider importers, CLI/facade/entrypoint and
Service/identity/supplier/effect/adapter/consumer/root feedback closure remain,
followed by actual deletion of all other superseded modules/constructors/aliases.
13a deliberately preserves the existing mixed inventory/I/O/CLI test file and all
its assertions; Step 15 still cannot pass with flat mixed tests remaining. Step 14
frontend ownership is unchanged. **Do not mark Step 13 complete yet.**

## Step 13b progress: provider package actually deleted

After 13a's actual `io.py` removal, **13b deletes `src/openscope/importers/`** and
all four child modules, moving consumed local provider adapters to
`infrastructure/files/factor_importers/`. CLI and six existing test consumers use
canonical imports; source/wheel negative imports and deliberate old callable/report
pickle failures protect actual deletion. The optional `openscope[importers]` extra
is retained; it is not an old Python path. See
[PROVIDER_IMPORTERS.md](PROVIDER_IMPORTERS.md). Numerical/provider interpretation,
resource files and all existing test assertions are preserved.

**Step 13 is still not complete.** Remaining CLI/facade/entrypoint/root dataset and
Service/identity/supplier/effect/helper/adapter consumer closure must be independently
gated, then the remaining enumerated compatibility paths actually deleted—not
renamed into permanent wrappers. Existing flat provider/energy/Category 3 tests
change only imports here; their proper mixed-layout/harness/lifecycle closure stays
mandatory Step 15, not falsely completed by bulk relocation. Step 14 is unchanged.
