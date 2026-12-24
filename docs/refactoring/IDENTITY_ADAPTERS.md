# Identity 9c — concrete security and mail adapters

This separately gated extraction follows accepted 9b commit
`a2a27c98b66253b15b19893b38c05a9451ef7767`. It adds no identity feature,
password policy, schema, methodology, coverage/profile or runtime download.

## Owners and dependency direction

| Concern | Canonical implementation owner |
|---|---|
| PBKDF2 password encoder, historical scrypt verifier, fixed dummy hash | `infrastructure/security/passwords.py` |
| Configured Fernet cipher and UTF-8 token encode/decode | `infrastructure/security/identity_secrets.py` |
| pyotp secret/URI construction and mutable-user MFA verification | `infrastructure/security/totp.py` |
| Message construction, SMTP connection, TLS, authentication, send | `infrastructure/mail/smtp.py` |
| Existing normalization, TOTP window/replay, recovery, action/mail policy | `identity/domain/` — unchanged |
| Existing login/enrollment/recovery/provisioning orchestration | `identity/application/` — unchanged |

Adapters import no API module, concrete runtime Settings, FastAPI or SQLAlchemy.
Encryption and delivery read only structural configuration views; these are consumed
interfaces, not new configuration objects or copies. MFA accepts the existing
application User view, decrypt callback and clock. It mutates the same transaction's
user; it does not open sessions, commit, lock independently or contact a network.
Native encryption failures are existing `IdentityFailure(UNAVAILABLE, detail)`
values. Unexpected encoding/runtime exceptions are not broadened into availability
failures.

## Compatibility is temporary, not the final composition

- `api/auth.py` retains narrow `password_hash`/`password_matches` functions and the
  dummy constant reference. Historical function pickles still resolve these names.
  Matching resolves the old password-hash callback dynamically, including the
  password callbacks supplied by auth/manage composition.
- `api/identity_security.py` retains HTTP translation wrappers for cipher/encryption,
  the existing decrypt/cipher/clock seams, and the shared `smtplib` module patch seam.
  Supplier evidence/mail users still receive the same HTTP failures. Actual KDF,
  Fernet, pyotp and SMTP implementation bodies no longer live in these API modules.
- `api/identity_composition.py` delegates authenticator generation/provisioning to
  the canonical TOTP adapter. Its consumed password callbacks, legacy security
  translation and live Settings references remain. This does **not** claim that
  final transport/composition ownership has moved out of the API package.

New code should edit the canonical implementations. Existing interface consumers
are deliberately not migrated wholesale during this bounded gate. Steps 11/12
must finish canonical persistence and transport/composition ownership, and Step 13
must migrate remaining consumers and **delete** superseded legacy entry modules and
shims. Step 15 must still close the mixed test layout. None is waived by 9c.

## Preserved behavior and boundaries

Password encoding is still PBKDF2-HMAC-SHA256, 600,000 iterations and a token-hex
16-byte salt, with the exact versioned format. Historical scrypt uses 16384/8/1;
successful-login upgrade stays in the unchanged application workflow. Dummy input,
constant-time comparison and existing malformed-format behavior remain unchanged.

Fernet retains the exact token and UTF-8 formats and all three availability details.
Missing/invalid key validation still precedes mail configuration checks. Settings
are read at operation time, not cached. TOTP retains the existing three-step window,
replay check, recovery-code consumption and optimistic user-version protection.
Login still cannot send SMTP: mail is staged transactionally and sent only by the
explicit worker.

**Only the concrete SMTP operation moved, not the SQL worker.**
`api/identity_security.py` still temporarily owns outbox scanning, CAS claims,
leases, retries, body cleanup and supplier-event persistence. The worker still:

1. Checks readiness before querying; scans ordered IDs with the existing expiry,
   claim and five-attempt predicates and exact maximum semantics.
2. Claims for 120 seconds and increments attempts using the original CAS/transaction
   fences. A lost claim skips delivery after the existing row load.
3. Builds message headers **before decrypting**. The SMTP adapter therefore receives
   a lazy body callback, not already decrypted text. Header ValueError still escapes.
4. Connects with timeout 30, optionally starts TLS with the default context, optionally
   authenticates (empty password fallback), and sends via the context manager.
5. Catches only the existing OSError/SMTPException/HTTPException set. Failures retain
   body and postpone the claim 60 seconds with the same supplier failure audit.
   Success records delivery, erases body/releases claim, and records the same audit.
6. Runs the original final expired-body cleanup.

Delivery remains **at-least-once**, not exactly-once. Nothing here changes the
network/commit failure window or claims an external SMTP delivery test.

## Verification references

- `tests/integration/contracts/fixtures/identity-adapters-before.json.gz` is an
  intentional synthetic frozen contract, captured **before production edits** on
  9b under Python 3.11, 3.12 and 3.13 with byte-identical decompressed results.
  Its SHA-256 is
  `ec44d6b23bf8dc8e390f6310276360ba46d78b13bd766ea8373a7d74a785d9a7`.
- The fixture covers 17 encryption cases, 30 SMTP/outbox scenarios and historical
  password function pickle references. Genuine Fernet encoding/decryption is used;
  only test clock/IV are fixed (via `_encrypt_from_parts` for both Python/Rust
  cryptography implementations). This is **not** a production randomness change.
  SMTP, TLS context and supplier data are synthetic; no real message is sent.
- `test_identity_adapter_contracts.py` compares old formats/errors and exact SMTP
  traces/message serialization, persisted leases/attempts/bodies and supplier events.
  Existing 9a/9b frozen policy/workflow contracts remain unchanged and run as well.
- `tests/unit/identity/test_security_adapters.py` checks native availability failures,
  live keys/SMTP settings, UTF-8 error propagation, old patch seams, direct TOTP
  replay/recovery and absence of network calls during MFA.
- `tests/integration/architecture/test_identity_adapter_boundaries.py` enforces inward
  adapter imports, cold imports without API/HTTP/ORM and legacy delegation instead
  of copied implementations. Existing domain/application boundary checks remain;
  the policy-delegation check follows the two rules moved into the TOTP adapter.

Raw matrix, wheel, reconstruction and AST preservation evidence belongs in ignored
`.cache/verification/identity-adapters/` and the separate delivery evidence archive,
not in tracked source. See the delivery report for actual executed gate totals and
limitations. Hosted CI, deployment, Docker, real SMTP and live Arelle are not implied
by local refactor verification.

## Completed local gate

Full single-process pytest runs (not per-file shards):

| Python | Tests passed | Real PostgreSQL cases | Pytest duration |
|---|---:|---:|---:|
| 3.11.18 | 3,513 | 11 | 208.99 s |
| 3.12.16 | 3,513 | 11 | 216.53 s |
| 3.13.18 | 3,513 | 11 | 193.92 s |

All three JUnit results have zero failures, errors and skips. Python 3.13 reported
80 summary warnings, including SQLite resource warnings; unsuppressed shutdown
resource warnings may also appear outside the summary. This is not a warning-free
claim or an unrelated transaction/resource-lifecycle repair.

Ruff lint/format and existing strict docstring/annotation scopes passed; mypy passed
for 289 source/test files. Fresh installed-wheel checks passed on all three Python
versions, including all previous identity/reporting/resource checks, 166 installed
Python sources byte-identical to source and four new cold concrete-adapter imports.
The new frozen fixture also passed all 48 tests against an independently reconstructed
pristine 9b tree on each interpreter, without modifying its production source.
An independent inverse-AST verifier passed 21 preservation checks and checked 468
other original files byte-for-byte. Raw scripts/results are in the separate evidence
archive, not tracked output.

OpenAPI and generated TypeScript remain byte-identical. Frontend formatting,
TypeScript, Angular build and 13 unit tests passed; Playwright passed all 27 public
and all five workspace cases. Factor audit passed six manifests and 9,363 factors.
No hosted CI/push/deployment, Docker, external SMTP or live Arelle rerun is claimed.

**Next: separately gated 10a — supplier allocation policy.** Supplier 10b/10c,
persistence 11, API 12, actual shim deletion 13, frontend 14 and mixed-test/harness
closure 15 remain pending. The identity SQL worker remains assigned to the later
persistence/API gates, not silently declared finished here.
