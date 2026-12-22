# Refactoring prerequisite — baseline repairs (ADR-001, step 0)

The user approved [ADR-001](../adr/0001-target-architecture.md), including baseline
repairs before any production-package migration. This increment repairs test typing
and diagnoses the frontend runner. **No production module, frontend component, golden
reference, accounting formula, API schema or dataset was moved or changed.**

## Changes

- Annotated the existing fixture/builders and parametrized tests with concrete domain,
  client, database, filesystem, scalar and generator types.
- Added `tests/support_types.py`: concrete fixture tuple aliases, a small read-only
  HTTP response Protocol compatible with the installed Starlette transport, and a
  deliberately dynamic JSON-object alias for malformed-input and raw-response tests.
  `Any` is limited to heterogeneous JSON payload boundaries, not substituted for
  domain objects, repositories, clients or entire test functions.
- Added `tests/support_assertions.py`: explicit JSON-object shape, required XML element
  and non-null XML-text assertions. Database reads now assert a row exists before
  accessing it. Missing values fail tests rather than being cast away or omitted.
- Typed HTTP query dictionaries; used explicit Scope 3 enum values where required;
  retained every accounting expectation. The target tuple approximate comparison is
  expressed with `pytest.approx((100, 100))`, preserving values and default tolerances.
- Removed two obsolete typing suppressions; added **no new ignores**, excluded test
  files, skipped cases, or relaxed mypy settings.
- CI's Python matrix now executes **`mypy src tests`**, rather than `mypy src` alone.
- Recorded the accepted target architecture and test-name/parametrization preservation
  manifest. Existing sibling-test helper imports are not relocated in this prerequisite.

## Frontend worker diagnosis: an environment repair, not a test bypass

The initial read-only audit's two standard Angular unit attempts timed out before
assertions. With the original dependency tree on the mounted workspace filesystem,
a standalone JSDOM import took **37.493 seconds**. Installing the **same package lock**
on local temporary disk reduced that import to **435 milliseconds**. The unchanged
`ng test --watch=false` then executed **13 passing tests** across all four spec files.
No test environment, worker timeout, pool mode, assertion or source configuration
was changed. This is evidence of a dependency-filesystem startup bottleneck in this
sandbox, not a reason to weaken production or CI checks.

The workspace's ignored `web/node_modules` symlink now points to the local-disk install.
This environment-only setup is not committed and will need recreation after a fresh
sandbox snapshot. Local disk (`/var/tmp`) was used rather than keeping hundreds of MB
in `/tmp` RAM-backed storage on a 2 GiB host. CI retains its existing lockfile `npm ci`.

To recreate the sandbox-only install, choose a fresh local-disk directory:

```sh
mkdir -p /var/tmp/openscope-local-deps
cp web/package.json web/package-lock.json /var/tmp/openscope-local-deps/
(cd /var/tmp/openscope-local-deps && npm ci --no-audit --no-fund)
# Only replace an existing ignored dependency symlink, not source files.
ln -sfn /var/tmp/openscope-local-deps/node_modules web/node_modules
```

Use Node 22 as CI does. Do not overwrite a real `node_modules` directory with this
example command; either use its existing install or explicitly relocate it first.

## Verification and limits

| Gate | Result |
|---|---|
| Ruff check + format | Passed |
| `mypy src tests` | **Passed, 83 files; previously 421 errors** |
| All backend cases, existing per-file runner | **447 passed, 0 failed/errors/skips; includes 8 real PostgreSQL cases** |
| Angular unit tests | **13 passed**, unchanged assertions/configuration |
| Angular production build, TypeScript, Prettier | Passed |
| Browser projects | **27 public-demo + 5 authenticated passed** |
| OpenAPI + generated TS comparison | Byte-identical |
| Normal single-process pytest | **Incomplete: killed with exit 137; not a pass** |
| Production file moves | **Zero — blocked pending the required complete single-process gate** |

The next increment must diagnose test/app resource retention or obtain a successful
normal pytest run on an adequately resourced runner. It must not silently substitute
the per-file mode's passing result for that missing same-session evidence. See the
machine-readable verification (local artifact: `baseline-repair-verification.json`; see [evidence policy](EVIDENCE_POLICY.md)).

Final results are recorded in `baseline-repair-tests.json` and the accompanying
verification summary. Every original top-level test function name and parametrization
is retained: preservation manifest (local artifact: `baseline-repair-preservation.json`; see [evidence policy](EVIDENCE_POLICY.md)). Production
source, frontend source and `tests/reference/` are byte-unchanged against `dcf495a`.

A normal single-process pytest run was also attempted three times (including allocator
configuration experiments); the operating system
killed it with **exit 137** on this 2 GiB host before a complete report was produced.
It is **not** recorded as passed. The existing per-file subprocess runner executes
all test cases/assertions with real PostgreSQL and bounded retained app registries;
it has different cross-file session-sharing semantics. Normal full pytest remains
in CI and is not replaced or weakened. Hosted CI has not been run by this agent.

This prerequisite does not establish independent accounting assurance, add ESRS tags
or PCAF asset classes, or remove alpha/filing-compliance caveats. No production-package
move is included. Any unpassed required gate must be resolved before starting the
first leaf migration; do not treat an incomplete single-process run as a green result.

## Subsequent prerequisite resolution

The historical exit-137 results above remain unchanged. A later diagnosed cache
lifecycle repair now passes the mandatory normal single-process gate: **449 tests,
including 8 real PostgreSQL cases, no skips**. See [LIFECYCLE_REPAIR.md](LIFECYCLE_REPAIR.md)
for the before/after regression and full JUnit evidence.
