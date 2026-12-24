# Identity 9b — application workflows

This is the independently gated application extraction after 9a commit
`3117dfac4d97e970c3e51a14a146634da89d9d36`. It introduces no identity feature,
password policy, database schema or HTTP contract change.

## Where to edit

| Concern | Owner |
|---|---|
| Normalization, rate/MFA/action/mail policy | Existing `identity/domain/`; unchanged in 9b |
| Validated application input values | `identity/application/commands.py` |
| Failure categories and dependency bundle | `identity/application/models.py` |
| Consumed transaction/entity, crypto, entropy, settings and cookie boundaries | `identity/application/ports.py` |
| Current-user checks, password challenge and commit-before-cookie issuance | `identity/application/common.py` |
| Login/logout, session listing/revocation and event listing | `identity/application/sessions.py` |
| MFA setup/confirmation/disable and password change | `identity/application/enrollment.py` |
| Verification/recovery request/completion and activation | `identity/application/recovery.py` |
| Registration, administrator membership/invitations/deactivation and operator provisioning | `identity/application/provisioning.py` |
| Existing HTTP DTOs, route declarations, middleware, response/error mapping | Still `api/auth.py`, plus `api/identity_errors.py` |
| Existing SQL queries behind a scoped application port | Temporary `api/identity_store.py`; canonical persistence migration remains Step 11 |
| Composition, legacy security callbacks and response-cookie implementation | Temporary `api/identity_composition.py`; 9c canonical crypto/mail owners now live in infrastructure |
| Trusted operator credential validation and command parser | Still `api/manage.py` |

The auth module is reduced from **591 to 355 lines**. Its router no longer implements
SQL queries, ORM mutation, transaction commits, MFA generation or recovery workflows.
The middleware's request/origin/access gate and session resolution remain unchanged
for the later API/persistence closure; this is not a claim that every API module is
already a thin final interface.

## Application boundaries

The application imports only its own modules, identity-domain policy/clock and the
standard library. It imports no FastAPI, SQLAlchemy, API settings/DTO, pyotp,
cryptography, SMTP implementation, ambient clock or random generator.

- Entry points retain their exact existing Pydantic validation and map validated
  fields to immutable commands. Commands are not a second schema/validation system;
  direct callers must supply already validated values. Their reprs hide input values,
  including email, passwords, authenticator codes and action tokens.
- `IdentityContext` supplies live settings, transaction scopes, password/security
  operations, entropy and a clock. Settings are **not copied**: existing operator/test
  changes between calls remain visible.
- Entity Protocols are mutable **transaction-scoped views**, not detached snapshots.
  The bridge returns the actual existing mapped objects. It preserves ORM version
  guards, locking, autoflush, refresh-on-commit and rollback behavior.
- `Store` exposes only demonstrated operations: user/member/session/enrollment
  queries, tenant binding, staging/audit/outbox effects and explicit transaction
  controls. There is no generic query language, unscoped global session or unused
  repository abstraction in application code.
- The cookie port is an explicit effect, not a returned token that a handler might
  accidentally apply before commit. Issuance remains **stage session → commit → set
  cookie → identity projection**. Deletion remains at its original point as well.
- Application failures carry a category, exact existing detail and optional retry
  delay; only the interface maps them to HTTP status/headers. Known legacy security
  HTTP failures are temporarily translated at the bridge, not imported by use cases.
  Other exceptions retain their original propagation.

These are adapters needed to wire the extracted application, not completion of
Step 11 persistence. At the 9b gate all concrete implementations remained in place;
9c now moves PBKDF2/scrypt/Fernet/TOTP/SMTP into infrastructure, but deliberately
retains the SQL outbox worker for persistence closure. Do not leave the
explicitly temporary bridges/aliases behind after their owning migrations; Step 13
must delete compatibility entry modules after all consumers migrate.

## Transaction and security preservation rules

Keep the existing effect order when editing a workflow:

1. Registration gates and mail readiness precede workspace creation. Its initial
   workspace flush remains outside duplicate-user error mapping. The user-flush
   conflict path retains its explicit rollback; do not broaden that catch scope.
2. Login applies the account throttle before opening a user transaction, uses the
   same `SELECT FOR UPDATE`, and verifies a dummy hash for an unknown user. It keeps
   active/verified/MFA checks, historical scrypt upgrade, prior-cookie session removal,
   audit and issuance in the same order.
3. Current-user checks still re-read the user, enforce activity/admin role, then bind
   the tenant. Member lookup retains an explicit tenant predicate as well as existing
   RLS/ORM isolation. Do not infer visibility from a supplied member ID alone.
4. MFA replacement deletes and flushes the old enrollment before staging the new
   encrypted secret. Confirmation stages the user secret/step before verification,
   but failed confirmation must close/roll back the transaction without committing
   it. Success creates ten recovery codes, removes enrollment, revokes sessions,
   audits and issues a fresh MFA-authenticated session in the original order.
5. Password and token reset/recovery preserve second-factor requirements, action use,
   session revocation, audit and commit boundaries. Unknown/expired/used actions and
   unknown/ineligible account requests retain their exact errors/non-enumerating
   responses; do not consume a token on failed MFA.
6. Verification/invitation mail stays encrypted and queued in the **same transaction**
   as its user/action/audit changes. No SMTP request is added to login or a use case.
7. Session-scope exit adds no automatic success commit. Uncommitted user/action/
   enrollment/mail/audit changes roll back together through the existing Session
   context. Scoped `conflicts()` translates only the same uniqueness errors inside
   the original handled region. Other failures, including optimistic version
   conflicts and database failures, are not silently swallowed or remapped.
8. Operator credentials are validated before blank-workspace and duplicate-account
   checks, exactly as before. Provisioning still requires the trusted operator entry
   point; there is no unauthenticated bootstrap endpoint.

Cookie flags/path/max-age, endpoint names/statuses, all ten input DTO schemas and
19 prior public function signatures remain unchanged. `auth.identity` remains an
explicit compatibility alias to the behavior-equivalent projection implementation.
Original policy/helper pickle compatibility remains covered by the retained 9a tests.

## Evidence and test organization

Before source changes, all three supported interpreters captured the same **24 full
HTTP/SQLite workflow scenarios**, covering **81 responses/operator outcomes** and
final persisted user/session/action/enrollment/mail/audit state. IDs, time, TOTP and
workflow-only password callbacks are deterministic. The original real KDF/crypto
contracts and existing security tests are retained separately.

The only normalized nondeterministic output is audit timestamp values and cookie
expiry dates on deletion; all other response JSON, cookie attributes, cache/retry
headers, action/mail content and captured state are compared exactly. No ciphertext
byte-identity claim is made: encrypted mail/enrollment content is compared decrypted.
The decompressed fixture SHA-256 is
`5ae767c20eea7db5028d2ac534d128825f43a30b52c390299b0d61fa2cc32605`.

- `tests/integration/contracts/test_identity_application_contracts.py`: 24 frozen
  complete workflow scenarios; original 9a/reporting fixtures are retained.
- `tests/unit/identity/test_application.py`: 36 independent strict-autospec port tests
  for effect order, denial paths, scoped conflicts and failure before/after commit.
- `tests/integration/identity/test_store.py`: four real bridge tests, including atomic
  rollback of user/action/outbox/audit and explicit tenant selection.
- `tests/integration/architecture/test_identity_boundaries.py`: 26 added application/import/
  cold-import/router checks, without loosening the existing domain import allowlist.
- The existing hardening suite moved **byte-for-byte** from
  `tests/test_identity_hardening.py` to `tests/integration/identity/test_hardening.py`.
- The existing shared registration helper moved to `tests/support_identity.py`;
  workspace, energy, PCAF, supplier, PostgreSQL and XBRL consumers now import support,
  not another test module. Original test assertions are unchanged. The still-mixed
  workspace/other flat tests remain explicit Step 15 work, not silently deleted.

Independent source verification expands demonstrated ports back to the original
workflow ASTs and checks unchanged middleware/KDFs/DTOs/CLI, concrete cookie/query
expressions and unchanged assertions after import-only rewiring. The test fixture is
an intentional frozen correctness dependency. Raw logs, JUnit and preservation dumps
belong in ignored local storage or separate artifacts, never tracked reports.

## Reproduce gates

```sh
ruff check .
ruff format --check .
ruff check src/openscope/identity src/openscope/api/identity_store.py src/openscope/api/identity_composition.py src/openscope/api/identity_errors.py --select D,ANN --config 'lint.pydocstyle.convention="google"'
mypy src tests
pytest tests/unit/identity tests/integration/architecture/test_identity_boundaries.py tests/integration/identity tests/integration/contracts/test_identity_policy_contracts.py tests/integration/contracts/test_identity_application_contracts.py tests/test_workspaces.py
pytest --cov=openscope --cov-report=term-missing
python scripts/audit_factors.py --check
```

Use Python 3.11/3.12/3.13 and the existing `OPENSCOPE_TEST_POSTGRES_OWNER` for real
PostgreSQL cases. Fresh-wheel contracts, OpenAPI/generated TypeScript byte checks,
frontend formatting/types/build/unit tests and both browser projects are separate
acceptance gates. CI style scope now covers the consumed application and bridge code.

**9c has now followed as a separate gate; see [IDENTITY_ADAPTERS.md](IDENTITY_ADAPTERS.md).** Supplier,
persistence, API, actual Step 13 shim deletion, frontend and mandatory Step 15
remaining-flat-test closure are still pending. No new functionality or independent
production-readiness/security certification is implied by this refactor.

## Completed local gates

| Python | Full suite | Real PostgreSQL cases | Duration |
|---|---:|---:|---:|
| 3.11.18 | 3,428 passed | 11 | 204.44 s |
| 3.12.16 | 3,428 passed | 11 | 208.16 s |
| 3.13.18 | 3,428 passed | 11 | 204.79 s |

All runs have zero failures/errors/skips. This step adds 90 tests without deleting
existing assertions. Ruff/formatting, complete migrated-code docstring/annotation
gates and strict mypy (279 files) pass. Fresh installed-wheel workflow, policy and
prior reporting contracts pass on all three interpreters; all 160 installed Python
sources match this source tree.

OpenAPI/generated TypeScript remain byte-identical. Frontend formatting, types,
production build, 13 unit tests, 27 public browser tests and five workspace browser
tests pass. The factor audit passes for six datasets / 9,363 factors. Independent
preservation performs 91 AST/relocation checks; 444 other existing files are byte-identical.

Python 3.13 reports 83 warnings. SQLite ResourceWarnings remain unsuppressed,
including stderr outside the pytest summary. No warning-free claim is made.
Verification is local: no hosted CI run, push, Docker build, deployment, live SMTP
delivery or independent Arelle rerun is claimed. Raw evidence is separately archived.

## Follow-up 9c

Concrete KDF/Fernet/pyotp/SMTP owners have now moved to infrastructure; see
[IDENTITY_ADAPTERS.md](IDENTITY_ADAPTERS.md). This does not close the temporary SQL
worker, persistence or API-composition bridges described above. Steps 11/12 remain
required and Step 13 must delete superseded legacy entries after consumer migration.
