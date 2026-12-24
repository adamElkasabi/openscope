# Contributing and verification

Use Python 3.11, 3.12 or 3.13 and Node 22. Install backend development dependencies
with `pip install -e '.[dev]'` and frontend dependencies with `cd web && npm ci`.
Do not change financial/security semantics or add methodology coverage as part of
an ownership-only refactor.

## Test ownership

- `tests/unit/<feature>/`: in-memory domain/application contracts, deterministic
  fakes and explicit inputs. No database, HTTP, filesystem, provider or network
  adapters, including indirect imports through shared helpers.
- `tests/integration/contracts/<feature>/`: frozen/independent correctness references
  loaded at the harness boundary. Never replace reference expectations with values
  calculated by the implementation under test.
- `tests/integration/infrastructure/` and `interfaces/`: real adapter and transport
  behavior. `tests/integration/architecture/` reads source, spawns cold imports and
  checks actual composition; these are integration checks, not pure unit tests.
- `tests/support/builders/`: implemented typed builders, not imports from test files.
  `contracts/` holds shared assertion/types/reference support; `framework/` owns
  test resources. Resolve repository fixtures through `tests.support.paths.REPO_ROOT`.

There must be no flat `tests/test_*.py`, root compatibility support shims or imports
from sibling test modules. Extract real shared implementations before splitting a
mixed test. Preserve every parametrized case, independent reference and assertion.
Moving a test does not justify deleting it or changing its expected numerical result.

## Backend acceptance

```sh
ruff check .
ruff format --check .
mypy --no-incremental src tests
python scripts/verify_docs.py
python scripts/audit_factors.py --check
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python scripts/verify_unit.py
# Isolated TEST owner only. Fixtures create/drop random schemas and restricted roles.
export OPENSCOPE_TEST_POSTGRES_OWNER='postgresql+psycopg://.../openscope_test'
python scripts/verify_backend.py
```

Run the **complete suite in one pytest process on each supported Python version**.
Collection-only, per-file runs and unit-only runs are useful diagnostics, not full
acceptance. Without the PostgreSQL owner, PostgreSQL tests intentionally skip; that
is not proof of RLS/concurrency acceptance. CI retains its dedicated PostgreSQL gate.
Run the documentation/annotation commands in `.github/workflows/ci.yml` as well.
`verify_docs.py` checks local Markdown file destinations, not remote URLs or heading
fragments. For script options, use `python scripts/verify_backend.py --help` and
`python scripts/export_openapi.py --help`.

ResourceWarning and pytest unraisable warnings are errors. The app lifespan closes
its database pool on shutdown. Integration-test ownership closes clients, sessions,
connections and engines before evicting FastAPI callable-classification caches.
Neither warning filtering nor garbage collection substitutes for resource closure.
Use `with TestClient(app)` for a real app lifespan, and `with Database(url)` for
explicit non-server ownership. Do not dispose an engine while its requests are live.

## Frontend and browser acceptance

```sh
cd web
npm run lint
npm run typecheck
npx prettier --check 'src/**/*.{ts,html,css}' 'scripts/*.mjs' eslint.config.mjs \
  playwright.config.ts 'e2e*/**/*.ts'
npx ng test --watch=false
npx ng build
npx playwright install chromium
npx playwright test
```

`playwright.config.ts` is the only browser configuration. It preserves desktop and
mobile public-demo projects and the authenticated `workspace-chromium` project.
Two separate databases and servers are mandatory: public mode never enables auth;
workspace mode never enables public-demo access. Defaults are ports 8765/8766;
`E2E_PORT` and `E2E_WORKSPACE_PORT` can override them independently. On memory-limited
hosts, run `E2E_MODE=public npx playwright test` and then
`E2E_MODE=workspace npx playwright test`, using the same configuration. The default
`all` starts both isolated servers. Invalid modes are rejected. Project filtering
(e.g. `--project=workspace-chromium`) does not merge the security modes.

`e2e-support/fixtures.ts` owns runtime/CSP checks and accessibility helpers. Expected
negative HTTP resource messages must be declared by exact endpoint/status; they do
not exempt JavaScript errors or CSP violations. Keep stale-export, negative-access,
mobile, WCAG and independent authenticator assertions. Scanner and security-key
values in this harness are deterministic **test fixtures**, not production controls.
Never pass authenticator secrets in process arguments.

Regenerate/check OpenAPI and generated TypeScript with `npm run gen:api` and inspect
the diff; an ownership-only change should not alter that public contract. Follow
`docs/XBRL_VERIFICATION.md` for the independent pinned-taxonomy Arelle gate, including
its expected negative case. Internal subset checks are not a replacement for Arelle
and neither establishes complete ESRS filing compliance.

## Evidence and delivery

Keep raw logs, JUnit, collection/move/assertion reports and migration scripts out of
tracked source. Use ignored `.cache/verification/` or CI artifacts; see
[the evidence policy](docs/refactoring/EVIDENCE_POLICY.md). Frozen contract fixtures
are intentional source, not generated run logs. Acceptance also requires package
installation and source/patch reconstruction. Do not push or deploy without an
explicit request.
