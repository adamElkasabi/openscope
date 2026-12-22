# Accepted 12a configuration and middleware references, before 12b

Captured from production-pristine commit
`2ffc4503c22e26ed0cc4ed5b00fbf1af18f99fff`. Every capture asserted that exact HEAD
and an empty entire `src/` status (including untracked files). All data is synthetic.
The final fixture was independently captured and tested before extraction on Python
3.11.18, 3.12.16 and 3.13.18; all three produced identical decompressed SHA-256:

`584a6b89ddd88b5af42369e9cf0ec44f32ee752475bec78be61946c430e41cc7`

`configuration-middleware-before.json.gz` contains **156 scenarios** plus **five
historical constructor signatures/class pickles**, for 161 parametrized checks.

- Environment defaults, strict `== "1"` booleans, paths/duplicates/whitespace,
  filesystem-read and error precedence, optional example-rule addition/idempotence.
- Security-header path selection, frame overrides, raw header order and downstream
  header preservation, including error-status responses.
- Rate-limit method/path/client guards, exact window boundaries/ceil/retry content,
  zero/negative values, counting failures, and bounded idle-client cleanup.
- ASGI evidence body guard, exact/multi-chunk limits, the actual 5 MiB + 64 KiB
  boundary, disconnects, replay/delegated receive, bypasses and ignored declared
  length; large synthetic byte values are retained as length plus SHA-256.
- Authentication origin/throttle/session/user/expiry/verification/MFA/role/public/
  self-service gates, callback/session/state sequence, early-return cache headers,
  and SQL-versus-other error handling. Existing live old-module seams are exercised.
- Four real assembled application stacks: shared, authenticated, public demo and
  CORS/public demo; ordered middleware names and complete response status/headers/
  body digests. The limiter's existing explicit clock argument is fixed, not its
  behavior replaced.

The preliminary probe expanded from 151 to 156 cases while production was pristine.
Before the final capture, input mappings were JSON-canonicalized **before execution**
so sorted fixture serialization cannot silently change raw input header order on
replay. This resolved a pre-extraction fixture-input ordering bug, not a production
behavior difference. Frozen outputs retain their complete ordered header lists;
no migrated-code result was used to create expectations. Never regenerate this
fixture from extracted production code.

The tests are bounded independent references, not proof for every input or future
dependency release. Raw capture scripts, verification logs and JUnit remain ignored
local/external evidence, not tracked run-output dumps. Step 13 must actually remove
compatibility constructors/aliases and provide deliberate import/pickle guidance.
