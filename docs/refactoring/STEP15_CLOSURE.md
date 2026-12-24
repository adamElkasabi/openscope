# Step 15 — test ownership, shared harness and lifecycle closure

This is an ownership/lifecycle increment, not a new calculation method, financial
interpretation, external certification or expansion of accounting coverage. The
accepted architecture remains [ADR-001](../adr/0001-target-architecture.md).
Contributor commands and boundaries are in [CONTRIBUTING.md](../../CONTRIBUTING.md).

## Implemented ownership

All 29 former flat `tests/test_*.py` files are removed. The implementation does not
leave root support proxies or rename sibling-test imports into another coupling.
Shared helper definitions are implemented under `tests/support/builders/`; the
former shared modules have actual owners under `builders/`, `contracts/` and
`framework/`. Package initializers are inert, not compatibility re-export shims.
Repository fixtures resolve through `tests.support.paths.REPO_ROOT` rather than
assuming how deeply a moved test is nested.

| Former mixed tests | Dependency-specific owners under `tests/` |
|---|---|
| AIB, EEA, Category 3, own-operations energy | `integration/contracts/accounting/`, `integration/infrastructure/{files,datasets}/`, `integration/interfaces/{api,cli}/` as consumed |
| DESNZ, factor editions, USEEIO | `integration/infrastructure/{files,datasets}/` |
| Classification | `integration/contracts/classify/{pipeline,review,rules}/`, `integration/infrastructure/{ai,files}/`, `integration/interfaces/cli/` |
| Inventory/calculator/money/independent accounting | `integration/contracts/accounting/`, file/CLI boundaries; the empty in-memory inventory case is in `unit/accounting/domain/` |
| Pathways and targets | `integration/contracts/planning/`, serialization/API/CLI boundaries; direct capital-recovery arithmetic is in `unit/planning/` |
| Disclosure, heat/energy completeness, XBRL | `integration/contracts/reporting/`, serialization/API/CLI boundaries as consumed |
| Legacy PCAF explicit-input arithmetic/validation | `unit/pcaf/` |
| PCAF v2 frozen references and files | `integration/contracts/pcaf/`, `integration/infrastructure/files/` |
| API, workspaces, protection, PCAF/XBRL transport | `integration/interfaces/api/` |
| PostgreSQL isolation | `integration/infrastructure/persistence/`; repository-worker and workspace-orchestration PostgreSQL consumers import the implemented shared fixture |
| Application resources | `integration/framework/` |
| Supplier package contract | `integration/packaging/` |
| Shared numeric assertion contract | `unit/support/` |

Existing mislabeled unit tests also move when they cross a real boundary: HTTP DTOs,
middleware, settings, identity security, supplier byte/file handling, persistence,
reference-file snapshot workflows, actual upload cleanup, and two factor-reader
checks that monkeypatch the file-loading library facade. Architecture tests read
source, spawn interpreters and inspect actual FastAPI composition; their unchanged
cases now live in `integration/architecture/`, not the pure-unit tree.

The existing supplier support-import guard is intentionally strengthened from four
hard-coded filenames to the entire support/integration tree, rejects both forms of
sibling-test imports, and prevents flat-test/root-support regressions. It is the
only test definition whose assertion AST changes. Numerical/workflow/independent
correctness assertions are not rewritten. Collection identities and assertion
manifests are external evidence, not generated tracked source.

## Explicit resource ownership

`Database.close()` and its context manager dispose the owned pool. Constructor
failure closes a partially initialized engine. The app composition root delegates
shutdown to `composition.lifecycle.application_lifespan` and disposes its database
if construction fails. Operator CLI and OpenAPI export boundaries close their
owned database before returning/removing temporary directories. No commit, tenant,
RLS, transaction, authentication or arithmetic policy changes accompany closure.

Integration tests register actual clients, SQL sessions, connections and engines
and close them in ownership order before FastAPI callable-cache eviction and
collection. Closed context-managed clients are removed from tracking immediately,
so the existing weak-reference service/factor regression remains meaningful.
The module-scoped XBRL client fixture now yields within real client lifespans and
tears down both clients; it no longer returns unowned clients. Native SQLite
transaction contexts now have an outer `closing(...)` owner as well: a SQLite
transaction context alone does not close its connection. Pure units never
load this framework/adapter harness.

ResourceWarning and pytest unraisable-exception warnings are errors, not ignored
or filtered away. Garbage collection only follows actual closure and derived
framework-cache eviction; it is not the database cleanup mechanism.

## One browser harness, separate security modes

`web/playwright.config.ts` is the only configuration. It retains desktop/mobile
public-demo projects and the authenticated `workspace-chromium` project, with
distinct databases, ports and server environment policies. Reusing existing
servers is forbidden; graceful SIGTERM lets the app lifespan finish. `E2E_MODE`
selects `all`, `public` or `workspace` without duplicating config or merging auth
policies. CI runs the two modes sequentially through that same configuration.

`e2e-support/fixtures.ts` implements common runtime/CSP and accessibility helpers.
The existing deliberately invalid PCAF request explicitly declares its endpoint
and expected 422 browser resource message; JavaScript and CSP errors never receive
that exception. Existing accessibility, mobile, stale-export, negative-access,
independent authenticator and workflow assertions remain. Authenticator secrets
still enter the independent Python authenticator through stdin, not arguments.

A dedicated strict `tsconfig.e2e.json` checks the harness and tests as well as the
existing strict app/test/template gates. Node 22 declarations are explicitly pinned.
The `playwright-core` peer is aligned to the existing Playwright runner's 1.63.0,
rather than letting accessibility typings resolve a different Page interface.
No application dependency or business feature is added by that alignment. The
workspace scanner is created by global setup, its path is stable across worker
configuration reloads, and teardown removes it; merely listing projects does not
create scanner files.

## CI and evidence

Each supported-Python matrix job now has an isolated PostgreSQL service and runs
the full suite in one process. The dedicated PostgreSQL gate includes all three
existing isolation/repository/workspace files. The pure-unit transitive-import
gate runs the existing cases without unrelated global pytest plugins. Backend
`verify_backend.py` runs the complete suite once, checks nonzero JUnit counts and
preserves failure status; it cannot silently succeed over an empty root-only glob.

Source-distribution packaging explicitly excludes installed frontend dependencies
and local Angular/build/browser output, including nested generated directories.
Raw logs/JUnit, exact case/move/assertion maps and migration scripts remain ignored
or external. Frozen reference/provenance/import-contract fixtures remain source.
The final external report identifies the exact source/patch base, supported-Python,
frontend/browser, PostgreSQL, independent Arelle, package and reconstruction results.
Successful local execution must not be represented as a new hosted CI run.

## Executed local core acceptance

- Complete single-process suites: Python 3.11, 3.12 and 3.13 each **5,572 passed**,
  including **17 real PostgreSQL cases**, with zero failures/errors/skips and no
  resource/unraisable warnings. Coverage remains 98%; this is not new accounting
  coverage or a claim that every possible input is supported.
- Strict Ruff/style/documentation/annotation gates and clean mypy analysis:
  **572 source files** on each supported Python environment.
- Existing pure-unit import audit: **563 passed** per environment, no transitive
  HTTP/database/filesystem/provider adapter imports.
- Frontend: **447 units / 71 files**, **321 boundary controls**, strict app/test/
  browser types and templates, formatting and production build.
- One browser configuration: **27 public desktop/mobile + 5 authenticated workspace**
  cases passed, retaining independent security modes and the existing assertions.
- OpenAPI and generated TypeScript remain byte-identical; all frozen references,
  example data, frontend application source and business-policy packages identified
  in the external preservation manifest remain byte-identical.
- Collection mapping: **5,572 original/current parametrized cases**, none missing or
  unexpected. Assertion ASTs: **815 of 816 identical**; the one architecture guard
  is strengthened. Of 59 extracted helper definitions, only the XBRL client
  fixture changes its AST for actual lifecycle ownership.

Independent Arelle, installed-package, exact ZIP/blob and deletion-aware patch/
physical-reconstruction receipts accompany the matching external delivery report.
They must remain distinct from collection-only and per-file diagnostic runs.
No push, hosted CI rerun or deployment is claimed.

A fresh locked `npm ci` was executed. The registry audit still identifies the
unchanged transitive development packages `css-what` (moderate) and `domutils`
(high); neither is upgraded, hidden or represented as a clean security audit by
this ownership change. See the external audit JSON and threat/coverage limits.
