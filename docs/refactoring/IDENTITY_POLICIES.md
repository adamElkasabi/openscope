# Identity 9a — existing policies and consumer-owned boundaries

This independently gated extraction follows completed reporting 8a–8d and its polish
commit `c882e79f903047bf2aa28e964ce1fb0da83ae543`. It does not batch the later
identity application-use-case or concrete-adapter moves into this step.

## Ownership and editing map

| Concern | Canonical owner after 9a |
|---|---|
| Email normalization and existing syntax checks | `identity/domain/policies.py:normalize_email` |
| Opaque identity-token, recovery-code and rate-key digest | `identity/domain/policies.py:digest` |
| Fixed-window rate key, retention and cleanup decision | `identity/domain/policies.py:rate_window` |
| Existing TOTP step matching and recovery-code removal decision | `identity/domain/policies.py:matching_totp_step`, `consume_recovery_code` |
| Action lifetime and purpose/use/expiry rule | `identity/domain/policies.py:action_expiry`, `action_unavailable` |
| Identity-mail URL/host/sender requirements and exact action message | `identity/domain/policies.py:require_mail_configuration`, `action_mail` |
| Immutable policy results | `identity/domain/models.py:RateWindow`, `ActionMail` |
| Epoch clock, explicit-time TOTP and read-only mail configuration contracts | `identity/domain/ports.py` |
| HTTP/DTO validation, middleware, handlers, session issuance and commits | Still `api/auth.py`; application extraction is 9b |
| SQL throttles, ORM mutation, action queries, outbox worker and audit writes | Still `api/identity_security.py`; applicable orchestration/persistence moves remain separately gated |
| PBKDF2/scrypt, Fernet, pyotp construction and SMTP | Still existing API implementations; concrete security/mail adapter extraction is 9c |
| Operator provisioning/commands | Still `api/manage.py`; application and entry-point moves remain pending |

No ORM entity is imported by the domain. It receives values and returns decisions;
the existing caller still mutates/version-checks/commits the user, action or outbox.
No database schema, tenant/RLS policy or HTTP endpoint is added or changed.

## Ports are small and actually consumed

- `Clock.time()` supplies epoch seconds. The existing API passes the time module;
  deterministic tests supply a counting fake. The policy reads it only at the
  existing decision point, including short-circuit behavior for used/wrong-purpose
  action tokens.
- `TotpCodes.at(for_time)` supplies a code at an explicit timestamp. The API constructs
  the existing pyotp instance **after decryption** and only for a six-digit candidate.
  The domain owns the existing ordered/replay-aware matching rule, not the TOTP
  algorithm, key custody or decryption.
- `MailConfiguration` exposes read-only URL, host and sender properties. The API
  supplies its existing settings object structurally; policy has no settings import.
  Encryption-key checking still precedes these requirements in the caller.

These are policy consumer boundaries, not a new pluggable crypto/mail framework.
There is no unused mail-delivery, password-store or repository Protocol. The actual
mail transport and full cryptographic service ports should be introduced with their
application consumers in the separately gated 9b/9c work, not guessed in advance.
Standard-library SHA-256 and constant-time comparison expressions are preserved;
password KDFs are not moved into the domain or replaced.

## Security behavior deliberately preserved

- Closed registration/auth defaults, CSRF/origin handling, IP/account throttles,
  session cookies/expiry/revocation, role/MFA gates and dummy-hash handling are unchanged.
- Versioned PBKDF2-HMAC-SHA256 remains 600,000 iterations. Historical scrypt reading
  and successful-login upgrade logic are unchanged, not silently retired.
- Current email syntax is not tightened during extraction. Pydantic still owns the
  same minimum/maximum lengths and the exact same transport schemas.
- Rate keys remain SHA-256 identities of key plus integer fixed-window index. Atomic
  database upserts and cleanup SQL are unchanged. No raw IP/email is newly stored.
- MFA still strips outer whitespace/spaces, decrypts before matching/recovery fallback,
  checks previous/current/next steps in that order, rejects already-consumed steps,
  and falls back to a separately valid recovery code. A failed decision does not
  mutate the user. Last-code consumption returns an empty list, **not** failure.
- Recovery identities remain user-bound and lowercase-normalized; duplicate matching
  stored hashes are all removed as before. Existing ORM version guards remain intact.
- Verify/activate links last one day; reset (and the existing unknown-purpose lifetime
  fallback) lasts 15 minutes. Expiry is inclusive. The existing truthiness treatment
  of `used_at` is preserved; this refactor is not a silent hardening change.
- Action invalidation, row locks, user-active checks, error text/status/precedence,
  token-fragment links and exact mail content remain unchanged. Unknown action mail
  purposes still raise the original KeyError after the same queue operations.
- Mail-key validation remains before URL checks, and URL checks precede sender/host
  checks. Malformed-URL parser ValueErrors are not accidentally remapped to HTTP 503.
- Encryption, retries, CAS leases, expiry/body erasure and supplier mail audit events
  are unchanged. No SMTP call is added to login or any domain function.

`api.identity_security.digest` remains an explicit alias to the canonical function,
including loading a genuine old function pickle. This is not an assertion that the
API module is already an alias-only shim: it still owns concrete pending work.
Any compatibility aliases introduced during the full migration must be removed at
Step 13, not left permanently.

## Preservation and tests

Before implementation changes, all three supported interpreters captured the same
109 deterministic synthetic cases at the old API boundaries. They cover normalization,
modern/historical passwords, exact hashes, MFA state changes and failure precedence,
mail readiness, queued message bytes/actions, action expiry and persisted throttle
rows. Test secrets are public synthetic fixtures; no customer data or live mail is used.
The decompressed fixture SHA-256 is
`f03a116c0b5e612cc81ad3e6adf066e815aee66c5b093fe56bb20dcb197bba88`.

A pristine Git snapshot of the same baseline additionally captured ten DTO schemas,
19 function signatures, routing constants, the dummy hash and a genuine old digest
pickle on all three interpreters. All captures match across versions. These frozen
inputs/expectations are intentional test dependencies, not raw logs.

- `tests/integration/contracts/test_identity_policy_contracts.py`: 123 frozen-boundary,
  schema/signature/alias/pickle tests.
- `tests/unit/identity/test_policies.py`: 42 independent policy and dependency-order
  tests using fake ports, including nonmutation and immutable results.
- `tests/integration/architecture/test_identity_boundaries.py`: 26 owner/import/cold-import/
  delegation guards, with negative examples for HTTP, ORM, crypto implementations,
  ambient time and I/O.
- Existing identity, workspace, supplier, PostgreSQL, reporting and browser assertions
  are retained unchanged. No flat-test relocation completion is claimed in 9a;
  application-coupled identity fixtures remain for 9b and the mandatory Step 15 gate.

Independent AST checks preserve the complete auth executable tree except the delegated
email validator and new import, unchanged concrete adapter/worker functions, exact
mail content and policy expressions, and the entire SQL throttle after substituting
policy result fields. All unrelated baseline files remain byte-identical. Raw logs,
JUnit and preservation dumps stay ignored or in a separate evidence archive.

## Reproduce gates

```sh
ruff check .
ruff format --check .
ruff check src/openscope/identity --select D,ANN --config 'lint.pydocstyle.convention="google"'
mypy src tests
pytest tests/unit/identity tests/integration/architecture/test_identity_boundaries.py tests/integration/contracts/test_identity_policy_contracts.py tests/test_identity_hardening.py tests/test_workspaces.py
pytest --cov=openscope --cov-report=term-missing
python scripts/audit_factors.py --check
```

Run the full suite on Python 3.11/3.12/3.13 with the existing real PostgreSQL owner
configuration (`OPENSCOPE_TEST_POSTGRES_OWNER`). Independently verify installed-wheel
contracts, generated OpenAPI/TypeScript byte comparisons and complete frontend
formatting/types/build/unit/public/workspace browser gates. The CI identity style
scope is extended rather than weakening existing checks.

Next is **9b: identity application use cases**; **9c: concrete security/mail adapters**
remains a separate gate. Supplier 10a–10c, persistence 11a–11c, API 12a–12c, actual
Step 13 compatibility-shim deletion, frontend 14a–14i and final Step 15 test-layout
closure remain pending. This refactor is not an independent security audit, a
production-readiness certification or an identity functionality expansion.

## Completed local gates

| Python | Full suite | Real PostgreSQL cases | Duration |
|---|---:|---:|---:|
| 3.11.18 | 3,338 passed | 11 | 193.95 s |
| 3.12.16 | 3,338 passed | 11 | 189.32 s |
| 3.13.18 | 3,338 passed | 11 | 189.46 s |

All runs have zero failures/errors/skips. This step adds 191 tests. Ruff/formatting,
identity and complete migrated-domain/adapter docstring/annotation gates, and strict
mypy (262 files) pass. Fresh installed-wheel identity and prior reporting contracts
pass on all three interpreters; all 148 installed Python sources match the tree.

OpenAPI/generated TypeScript remain byte-identical. Frontend formatting, types,
production build, 13 unit tests, 27 public browser tests and five workspace browser
tests pass. The factor audit passes for six datasets / 9,363 factors. Independent
preservation performs 16 AST checks; 440 other existing files are byte-identical.

Python 3.13 reports 83 warnings; SQLite ResourceWarnings remain unsuppressed,
including stderr outside the pytest summary. This is not a warning-free claim.
No hosted CI run, push, Docker build, deployment, live SMTP delivery or independent
Arelle rerun is claimed. Raw verification output is separately archived, not tracked.
