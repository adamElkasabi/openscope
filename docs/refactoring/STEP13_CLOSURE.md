# Step 13 — actual compatibility deletion and final native composition

This closes the Step 13 ownership/deletion checklist after separately accepted
13a (CSV/JSON I/O) and 13b (provider importers). It is **not** Step 14 frontend
ownership or Step 15 mixed-test/harness/lifecycle closure. Earlier milestone docs
are historical descriptions of their then-temporary bridges; this document
supersedes those pending Step 13 items. The external delivery report records final
observed gates, warnings, preliminary failures and exact commit/tree/artifact hashes.

## What is actually gone

There is no replacement shim, import hook, sys.modules registration or fabricated
`__module__`/`__qualname__` in production. Source and fresh-wheel negative tests
require **49 enumerated old module/package paths** to be absent (including prior
13a/13b removals), and the previous provider checks cover all four removed children.

- Root `errors`, `gwp`, `money`, `units`, `models`, `engine`, `inventory`, `energy`,
  `quality`, `pathway`, `targets`, `disclosure`, `xbrl`, `xbrl_catalog`, `pcaf_v2`,
  `cli`, the already removed `io` and `importers` package.
- All eight old `classify/{models,rules,memory,review,evaluate,pipeline,llm,ledger}`
  modules; the genuine classification feature package remains.
- Old `factors/registry.py` and `pcaf/_v2.py` compatibility entries.
- The **whole old `api/` package**, including app/auth/extension/router factories,
  Service, db/RLS/Settings/protection/schema exports, identity/supplier context/
  store/security/error/worker/constructor bridges, management and empty initializer.
- Reverse HTTP-to-application compatibility mappings
  `identity_errors_from_security` and `supplier_errors_from_legacy` are removed,
  not retained unused in the new error owner. HTTP failures are now mapped once.

The source root now contains only the intentional library initializer, application
bootstrap and real package/data entries. Domain feature packages, versioned PCAF
models/dispatch and the small intentional public library facade are not deleted
indiscriminately. `openscope[importers]` remains an installation extra, not a module.

## Final consumed ownership, not a renamed Service

### CLI and public library

`interfaces/cli/main.py` owns argument parsing/dispatch only. Catalog, inventory,
provider input, planning/disclosure and classification/review commands have their
own modules, using the existing domain/application/file/serialization owners.
Trusted operator commands now run through `interfaces/cli/manage.py`. The console
entry point in packaging points to `openscope.interfaces.cli.main:main`.

`interfaces/library/` owns the **intentional public convenience API**: default-sample
Calculator, loading-capable factor registry/rules/memory/money tables and review
clock/file conveniences. These have one real definition each; they inherit/reuse
canonical policies and adapters, never reimplement accounting. They are not aliased
back to deleted modules. Root `Calculator`/`FactorRegistry`, the factor feature
facade and outward classification conveniences are resolved **only on explicit
request**. Cold imports of accounting/classification/factors/planning/reporting/
identity/suppliers/workspace no longer import infrastructure or dataset loaders
transitively through package initializers. Explicitly asking for a loading API is
not claimed to be a pure domain operation.

### Workspace transport

`interfaces/api/workspace/` contains distinct catalog, inventory, classification,
retention, reporting and demo adapters. `Workspace` is a dataclass of **six explicit
feature handles**, with no Service-shaped forwarding methods, inheritance mixins,
`__getattr__` dispatcher or hidden registry. Routes and supplier assembly consume
those handles directly. Existing use cases remain under `workspace/application`;
SQL/repository algorithms remain under native persistence. This is not the original
487-line Service copied under another name. The graph is assembled once per app;
registry/rule merge order and live settings, LLM optionality, upload cleanup,
retention timing, borrowed sessions and demo behavior remain deliberate.

### Identity, suppliers and effects

- `composition/identity.py` and `composition/authentication.py` assemble application
  contexts and middleware lookup/throttle effects over the actual native owners.
  Session stores live in native persistence; action invalidation/encrypted outbox
  staging is `persistence/sqlalchemy/identity_actions.py`. Crypto/MFA/mail readiness
  use native, non-HTTP `security/identity_effects.py`. Versioned password encodings,
  historical scrypt verification/upgrades and the fixed dummy hash are unchanged.
- `composition/suppliers.py` borrows the caller's actual tenant-bound transaction.
  Native supplier workflow adapters receive explicit inventory lookup/analytics
  callbacks, not a legacy module object or ambient Service. Existing domain
  allocation plans/token inputs, snapshot-copy/lineage/version/commit semantics,
  projections, evidence ordering and append-only event behavior are retained.
  A minimal read-only `inventory_id` accessor is added to the **already consumed**
  allocation-input protocol; no policy is added. Already HTTP-validated allocation
  payloads retain the exact JSON token input while their date fields are materialized
  for the existing structural domain input. No financial period or basis is inferred.
- Byte limits/crypto/integrity operations live in `files/evidence_effects.py`,
  using the existing concrete validator. `interfaces/api/supplier_effects.py`
  owns HTTP actor/download/dependency projection only. Native application failures
  replace the old HTTP-to-application-to-HTTP round trip; HTTP status/details,
  security headers and failure precedence remain frozen.
- `infrastructure/workers/{mail,scanning}.py` assemble actual SMTP/scanner/crypto
  effects over the existing native lease/lock/audit workers. Operator commands use
  these directly. No API worker export or old constructor remains. No real SMTP,
  antivirus certification or deployment is implied by deterministic local probes.

`bootstrap.create_app` consumes only these final contexts, feature handles and
native routers/middleware. Existing construction order, public-demo/private-mode
rejection, shared session dependency and tenant/body/auth/security boundaries remain.
Native ASGI deployment/OpenAPI entry points remain `interfaces.api.app`/bootstrap.
The app-state `service` slot retains its existing externally observed lifetime,
but now contains the explicit feature graph rather than the deleted Service class.

## Deliberate import/constructor/pickle break and release guidance

These are **breaking source/API ownership changes**, not a backwards-compatible
patch release. Current development metadata remains 0.15.0 so existing wire/version
references are not silently changed. Do not publish these artifacts as an unchanged
0.15.0 maintenance release: assign and communicate a breaking release (for example
0.16.0 under the current pre-1.0 versioning) before publication, coordinating clients
that pin the API version string. No publication/version bump is claimed here.

Common migration examples:

```python
# Small supported library convenience facade remains intentional.
from openscope import Calculator, FactorRegistry, Inventory

# Explicit pure owners and file/resource boundaries.
from openscope.accounting.domain.calculator import Calculator as PureCalculator
from openscope.accounting.domain.models import ActivityRecord, EmissionResult
from openscope.factors.domain.models import EmissionFactor
from openscope.factors.domain.registry import FactorRegistry as PureRegistry
from openscope.infrastructure.datasets.factors import load_bundled_factors
from openscope.infrastructure.files.activities import read_activities
from openscope.infrastructure.files.results import write_results
from openscope.shared.errors import OpenScopeError
from openscope.shared.gwp import GWPSet
from openscope.shared.reporting import Scope, Scope2Method, Scope3Category

calculator = PureCalculator(load_bundled_factors())
```

Other owner families:

| Old entry | Explicit replacement |
|---|---|
| `openscope.units`, `gwp`, money values, errors | `openscope.shared.*`; money CSV loaders in `infrastructure.files.money` |
| Money loading subclasses | `interfaces.library.money` (or pure values plus explicit CSV loaders) |
| `openscope.engine` / loading registry | `interfaces.library.calculator` / `interfaces.library.registry`; root convenience imports remain |
| `openscope.energy`, inventory, quality | `accounting.domain.{energy,inventory,quality}` |
| `openscope.models` | Accounting/factor domain models and shared reporting identifiers, not a recreated aggregate module |
| Classification model/rule/memory/review/evaluate policies | `classify.domain.*`; pipeline in `classify.application.classify_ledger` |
| Classification loading/default/clock conveniences | `interfaces.library.{rules,memory,review,evaluation}` or explicit infrastructure file/dataset functions |
| Classification provider / ledger CSV | `infrastructure.ai.anthropic` / `infrastructure.files.classification_ledger` |
| Planning and targets | `planning.domain.{models,pathways,target_models,targets}`; renderers in `infrastructure.serialization.planning_targets` |
| Disclosure | `reporting.application.build_disclosure`, domain values/readiness/metrics; renderers in `infrastructure.serialization.disclosure` |
| XBRL | `reporting.domain.xbrl_*`, `reporting.composition` and concrete serialization adapters |
| `pcaf_v2`, `pcaf._v2` | `pcaf.schemas.v2`, `pcaf.application.calculate_portfolio`, method/coverage owners or `pcaf.dispatch` |
| `api.db`, RLS, Settings | Native persistence `models`, `database`, `sessions`, `rls`; `infrastructure.system.settings` |
| `api.schemas` / embedded DTO exports | The relevant `interfaces.api.schemas.<feature>` owner |
| Old Service methods | Explicit workspace feature handles built by `interfaces.api.workspace.composition.create_workspace` |
| Old API auth/body middleware constructors | Native middleware with explicit `bindings` / `file_limit` arguments; bootstrap composes them |
| Management / mail / evidence scan | `interfaces.cli.manage`; native `infrastructure.workers.mail` / `.scanning` |

Run `openscope` as before after installing the new package. Explicit module/operator
invocations are now:

```bash
python -m openscope.interfaces.cli.main --help
python -m openscope.interfaces.cli.manage --help
uvicorn openscope.interfaces.api.app:app
```

Pure Calculator still requires an explicit registry; the intentional root library
convenience keeps the previous default-sample signature. The concrete password
verifier exposes its existing explicit `hash_password` injection rather than an old
API wrapper patch seam. The native identity/supplier router factories take their
explicit context/bindings, not old database/Service factory signatures. Update
trusted integrations/tests to patch the actual native collaborator or supply the
explicit callback; do not restore compatibility modules to hide the break.

**Historical Python object pickles referencing deleted modules now fail**. This
includes affected functions, classes, report/registry/calculator objects, models,
DTOs/Settings/ORM entities and classification/PCAF/reporting aliases. Native object
round trips retain real owner metadata. Unaffected supported feature/native pickle
references are not remapped. No general pickle remapper, metadata forgery, automatic
customer unpickling or reinterpretation of serialized money/accounting inputs is
provided. Never unpickle untrusted input. If a trusted old object genuinely needs
export, use the pinned original trusted environment to export a reviewed explicit
data representation, preserve its version/basis/evidence and validate it at the
appropriate versioned native boundary—not by treating v1 financial data as v2.

Ordinary source CSV/XLSX/JSON, factor assets, persisted database rows, historical
PCAF snapshots/valuation locks, supplier revisions and accounting data are **not**
those Python import references. Their schema/interpretation has not changed. The
intentional PCAF facade still selects v1 defaults; dispatch and v2 remain explicit.
No new method, dataset coverage, rounding policy, FX assumption or schema migration
is included in Step 13.

## Preservation evidence and test migration honesty

The accepted 13b archive is the independent source baseline. The executable audit
has **31 checks**: all **18 CLI functions**, seven public loading/default convenience
owners, and **28 complete Service feature methods** preserve their executable AST
with explicit import/feature dependency rewiring and documentation/type qualification
separated. Existing SQL/database/session/listener/mapper/worker implementations are
byte-identical. **112** existing domain/application/shared/schema/legacy files,
**all 59 prior frozen fixture/provenance files**, and **76** frontend/example/factor/
reporting data files are byte-identical. Three browser harness files change only
the removed ASGI/worker/settings/database import paths to their native owners. No expected number/wire/error/transaction
fixture was regenerated from migrated implementations.

Tests asserting that intermediate shims/constructors/pickles **still exist** cannot
remain valid after their required deletion. They are explicitly converted to absent
old-import/required-old-pickle-failure checks, not restored aliases or silently
rewritten frozen expected values. Native numerical/JSON/wire/report/row checks
continue against the immutable fixtures. The small test-only owner inventory
`step13-import-owners.json` maps contract introspection to real native objects; it
never registers old modules. Runtime parameter/default contracts remain checked;
owner-qualified/type-only annotation spelling is separately strict-mypy checked.
The few intentionally changed native router/middleware/inventory-effect signatures
are asserted explicitly, not normalized away. The test-only historical pickle
boundary verifies failure and returns **no recovered object**; it never remaps.

One duplicated old-ASGI-entrypoint parameter case is retired with the deleted entry;
**72 new closure guards** replace it with whole-tree/source/fresh-wheel absence,
negative controls, cold inward imports, native facade/object round trips and explicit
feature graph checks. The full source collection is **5,572 tests** (net +71 from
13b). Raw migration manifests keep the exact retired intermediate assertions in
external evidence. Existing flat tests retain their numerical/workflow assertions;
this does **not** falsely claim their Step 15 layout/coupling cleanup is finished.

CI strict documentation/type gates now name native owners rather than nonexistent
shim files; no exemption or warning suppression is introduced. Acceptance includes
complete supported-Python suites with real restricted-role PostgreSQL, independent
CLI/library/workspace/identity/supplier/deletion slices, fresh installed-wheel frozen
contracts and cold/default/entrypoint/source checks, frontend format/types/unit/build/
both browser projects, byte-identical generated OpenAPI/TypeScript, factor/resource/
applicable XBRL gates and exact-tree delivery reconstruction. Raw logs/JUnit/JSON
verification dumps remain ignored/external, not tracked source.
