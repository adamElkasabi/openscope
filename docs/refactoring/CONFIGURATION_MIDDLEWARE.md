# Step 12b — consumed configuration and middleware ownership

This is the separate **12b** gate after accepted HTTP DTO gate 12a. It moves
configuration and middleware implementations, not feature routers or final
composition. **12c** must still extract thin routers/dependencies and the final
composition root. **Step 13 must actually delete** temporary compatibility modules,
constructors, aliases and superseded entry points. Step 15 mixed-test/harness
closure is not waived. No schema migration, new accounting method, additional
supported accounting coverage or frontend source change is included.

## Native owners and actual consumers

| Owner | Responsibility |
|---|---|
| `infrastructure/system/settings.py` | Existing mutable Settings dataclass, environment parsing, path-list parsing and optional demo-rule discovery |
| `interfaces/api/middleware/protection.py` | Security headers/CSP and existing per-process public-demo sliding-window limiter |
| `interfaces/api/middleware/authentication.py` | Request identity reset, origin/public/self-service/MFA/role decisions, throttle HTTP error mapping, final cache header |
| `interfaces/api/middleware/evidence.py` | Original supplier evidence ASGI path/method guard, bounded chunk buffering, disconnect handling and single replay |
| `infrastructure/persistence/sqlalchemy/authentication.py` | Original complete session scope, opaque-token lookup, expiry/user/verification checks, projection and identity-state writes |
| `suppliers/domain/evidence_policy.py` | One owner for the existing file/request/tenant byte quotas and file count |

All production Settings consumers now import its canonical owner. The real
`create_app` registers **native middleware classes**, not unused new copies or old
implementation subclasses. Existing security/protection classes and Settings are
identity-preserving exports at the old paths. The old auth and body-limit classes
are **constructor-only bridges** inheriting the native `dispatch`/`__call__` methods;
they preserve the old constructor signatures and historical class-pickle loads.
No second request/middleware algorithm remains there.

Native authentication middleware imports Starlette and its own minimal structural
configuration/state/effect contracts, not SQLAlchemy, Settings, API handlers,
concrete security adapters or persistence. Its explicit bindings separate throttle
availability handling from session lookup. The native persistence adapter consumes
only the structural output fields/callbacks it needs; it imports no HTTP/interface
package or full Settings object. It opens/closes the same original read-only
session scope, never adds a commit or tenant bind, and writes request identity
**inside that scope at the original sequence points**, not after a returned ORM
object's session has closed.

Temporary `api/auth.middleware_bindings` composes these effects through late-bound
old `security.throttle`, `digest`, `time.time` and `identity` seams. The body limit
uses a late-bound file-limit provider, also supplied by the historical constructor
and real app. Existing patch seams therefore remain live without native modules
importing the old API. Final wiring belongs in 12c, and these bridges must disappear
at Step 13, not become permanent adapters.

## Preserved configuration behavior

- No environment is read at constructor/import time; `from_env` still reads the
  live environment when called. Programmatic Settings remain mutable and keep
  independent list defaults.
- Booleans still mean **exactly `"1"`**. There is no new case folding, whitespace
  acceptance, Pydantic settings model, validation/coercion or new environment flag.
- Public-demo/auth defaults and the explicit shared-mode opt-in retain the same
  error precedence. Invalid SMTP-port/write-limit conversion errors occur at the
  original points; negative/zero values are not newly constrained.
- Ordered path/list parsing still strips entries, keeps duplicates and does not
  expand environment variables, tildes or relative paths.
- The moved module has one more package level. `_REPO_EXAMPLES` uses `parents[4]`
  instead of `parents[3]` to retain the **same repository/installed-relative root**;
  this is tested in source and installed wheels. Existing explicit demo/static
  paths and missing-path behavior are unchanged.
- Optional demo rules are appended only when originally eligible, remain
  idempotent and preserve existing lists. Programmatic construction does not
  acquire automatic `from_env` effects.
- The Settings class gets a documentation summary, not changed fields/defaults.
  Strict infrastructure D/ANN and a new full middleware D/ANN CI gate apply without
  suppressions; the existing DTO schema-safe documentation gate is unchanged.

## Preserved request semantics

Middleware **registration order is unchanged**. With CORS and public-demo limiting,
the request's outer-to-inner order remains CORS → demo limiter → security headers
→ GZip → authentication → evidence body limit → routing. No feature router,
exception handler, dependency/session generator, SPA mount or application lifecycle
implementation is moved into a new monolith in this gate.

- Headers still use `setdefault`, retain existing downstream values, select docs
  CSP only for the exact two docs paths, and preserve frame-policy behavior.
- The demo limiter remains **in-memory and per process**, not a new distributed
  security boundary. It trusts the server-resolved client, not raw forwarded
  headers. Guards, exact window expiry, rounding, rejection content/retry headers,
  failure counting and idle-client cleanup remain unchanged, including existing
  zero/negative-value behavior.
- The evidence limit still applies only to POST on the exact portal upload path,
  before multipart parsing/spooling. The original 5 MiB + 64 KiB envelope, strict
  greater-than rejection, multi-chunk handling, fixed error text, disconnect,
  replay and subsequent delegated receives are preserved. Declared Content-Length
  is not silently made a new policy.
- Authentication still resets stale request state first. It preserves early
  bypasses, origin-check precedence, the exact public/self-service sets, token
  length/expiry boundaries, active/verified/MFA/viewer rules and downstream order.
- Only the throttle's original SQLAlchemy availability category maps to 503;
  unrelated throttle errors and session-lookup failures are not newly swallowed.
- Existing early-return Cache-Control behavior is retained, not silently hardened
  as part of a structural move. Likewise outer middleware early returns are not
  given new headers by reordering the stack.

## Genuine before-edit correctness references

The final frozen source fixture was captured while **all production sources were
pristine accepted 12a**, commit `2ffc4503c22e26ed0cc4ed5b00fbf1af18f99fff`, and
independently checked before extraction on Python 3.11.18, 3.12.16 and 3.13.18.
All produced the same decompressed SHA-256:

`584a6b89ddd88b5af42369e9cf0ec44f32ee752475bec78be61946c430e41cc7`

That hash identifies the original capture. The fixture now also carries the
`HeadToGetMiddleware` entry added after 0.15.0 (decompressed SHA-256
`d2dbe7ffe91bfdfa9a906100e3699c8d0aa37cd2223fb084476b6be072aa68a9`); only the four assembled-stack order lists changed and every response
expectation was re-verified as byte-identical.

`integration/contracts/fixtures/configuration-middleware-before.json.gz` freezes
**156 scenarios plus five historical constructor signatures/class pickles**.
It preserves configuration/read/error order, full ordered response headers and
body content/digests, rate history, ASGI receive/send/replay/disconnect events,
authentication/session/state effects and four real assembled stacks. Capture
canonicalizes **inputs before execution**, so sorted fixture serialization cannot
reorder an input header mapping after the expected result was obtained. This fixed
a pre-edit probe bug before finalization; no extracted result supplies an expected
value. See the fixture provenance document. Never regenerate it from migrated code.

Pristine accepted-12a archives independently run the same **161 tests** on every
interpreter. These references supplement existing API/identity/supplier/PostgreSQL/
browser tests and are bounded, not a proof for every possible input/dependency.

## Native checks and preservation audit

New tests are in their mirrored owners already:

- **161** configuration/middleware historical contract checks.
- **25** architecture/negative-boundary/cold-import/consumed-ownership checks.
- **8** native middleware tests using explicit effects, no old composition.
- **3** native Settings tests.
- **7** real SQLite lookup cases checking reads, callback short circuits, projection,
  state and absence of commits/new writes.

The independent audit compares executable ASTs against accepted 12a: Settings
(with only the deliberate path-depth adjustment), protection, original HTTP auth
branches, the exact extracted session scope/state sequence, body handling and
quota values. All other API executable code remains the same after the two explicit
native-binding registration substitutions; all other changes there are imports.
The adapter module docstring was clarified to say **read-only session**, not
caller-borrowed transaction; that correction is separately recorded as executable-
AST and line-count identical.

Existing behavioral tests and their reference fixtures are not changed. The only
existing shared-test-helper extension allows the **exact Settings qualification**
move in old supplier helper signatures, after asserting canonical/old Settings
class identity. It retains the previous explicit ORM-name allowances and every
other signature character; no generic qualification stripping or forged module
metadata is used.

Cold tests reject native API/HTTP/ORM feedback as appropriate to each owner. The
pre-existing top-level facade's transitive dataset imports remain known Step 13
debt; no claim of total root import isolation is made. Existing flat tests remain
for their later owning migrations and mandatory Step 15 closure.

## Verification and evidence

Raw logs, JUnit, captures and audit scripts stay in ignored local storage/external
artifacts. Intentional frozen synthetic contract fixtures are source. Acceptance
uses complete single-process suites on all supported Pythons with the existing
real non-owner PostgreSQL cases, complete frontend/type/build/both browser gates,
byte-identical generated API contracts, factor/resource audits, installed-wheel
native/cold/old-contract checks, pristine references and exact-tree delivery
reconstruction. Pytest base and browser temporary files use native disk rather than consuming
RAM-backed `/tmp`; generated upload diagnostic paths retain the accepted default
tempfile location. No assertion, retry or timeout relaxation is introduced.

Consult the delivery report/evidence for observed counts, warnings and outcomes.
No hosted CI, push, deployment, Docker, real SMTP/antivirus certification or new
live Arelle execution is claimed. Next is independently gated **12c**, followed by
actual Step 13 deletion, Step 14 frontend ownership and Step 15 closure.
