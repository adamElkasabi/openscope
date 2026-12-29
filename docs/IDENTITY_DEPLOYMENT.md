# Hardened identity and isolation deployment

This is the current identity guide, superseding the original opt-in authentication design.
These are implemented controls, not an independent production-readiness certification.
Read the [coverage audit](audit/AUDIT.md) and residual risks before accepting customer data.

## Secure defaults

- Authentication **on**, public workspace registration **off**.
- Email verification **required**; MFA **required before private API access**. An unenrolled
  user can sign in to enroll MFA, but cannot read inventories, portfolios or supplier data.
- HttpOnly, Secure, SameSite=Strict cookies, opaque hashed sessions, expiry and revocation.
- Versioned PBKDF2-HMAC-SHA256 passwords, 600,000 iterations and random salts. Historical
  scrypt hashes remain readable and upgrade after a successful login.
- Atomic database-backed IP/account throttles shared across API processes and restarts.
  Fixed windows can permit boundary bursts; use gateway limits and body limits too.
- PostgreSQL runtime rejects owner/superuser/bypass/administrative roles and missing forced
  restrictive tenant RLS. SQLite remains **ORM-only isolation**, explicitly shown in the UI.

Outside the intentional public demo, environment configuration disabling authentication
also requires `OPENSCOPE_ALLOW_SHARED_MODE=1`. Shared mode is not safe for confidential data.
`OPENSCOPE_PUBLIC_DEMO=1` selects the shared demo; explicitly enabling auth with it is rejected.

## Install and migrate PostgreSQL

```sh
pip install -e '.[api,postgres]'
cd web && npm ci && npm run build && cd ..  # supported Node 22 runtime
```

Use a dedicated migration owner and a separate restricted runtime login. Example role
structure (set the password separately with your secret store or psql `\password`):

```sql
CREATE ROLE openscope_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
```

Back up first. Set `OPENSCOPE_DB_URL` securely to the **migration-owner** URL, then run:

```sh
python -m openscope.interfaces.cli.manage migrate
```

This performs additive identity migrations, preserves historical `legacy` ownership,
creates the capability resolver, and installs forced restrictive RLS and tenant-aware
parent foreign keys. Invalid pre-existing cross-tenant links cause migration failure:
investigate instead of weakening constraints. Run migrations once as a controlled deploy
step; concurrent rolling migrations are not supported.

Grant the runtime role DML, not DDL or owner membership:

```sql
GRANT CONNECT ON DATABASE openscope TO openscope_app;
GRANT USAGE ON SCHEMA public TO openscope_app;
GRANT SELECT,INSERT,UPDATE,DELETE ON ALL TABLES IN SCHEMA public TO openscope_app;
GRANT USAGE,SELECT ON ALL SEQUENCES IN SCHEMA public TO openscope_app;
```

Switch `OPENSCOPE_DB_URL` to the runtime login before serving. PostgreSQL automatic schema
migration is off by default. Never serve requests as the migration owner.

### RLS threat boundary

RLS now covers eighteen tenant-data tables (including the PCAF valuation ledger, the
assurance period-lock and restatement tables, the entity registry and the five
supplier evidence/history/inventory-lineage tables; see [supplier operations](SUPPLIER_ENGAGEMENT.md)): inventories, results, classification runs/lines/audits,
supplier memory, portfolios, frozen PCAF valuation baselines, supplier requests, security
events, the assurance period locks and restatements and the consolidation entity registry. Tenant identity is set transaction-locally after authenticated user or supplier-capability resolution. Pool reuse
cannot inherit the prior transaction's tenant. An extra permissive policy cannot override
the restrictive tenant boundary. Composite parent constraints reject cross-tenant links.

Identity/session/action/outbox/throttle tables are intentionally global identity
infrastructure. Supplier capability lookup resolves only a hashed capability, tenant and
request ID; the actual supplier record is then read/written under normal tenant ORM/RLS.

RLS does **not** protect against database administrators, stolen migration-owner credentials,
or arbitrary application-code execution controlling the tenant resolver. Operational
security, narrow grants, backups and independent review remain essential.

## Keys, HTTPS and email

Generate a Fernet key with `python -m openscope.interfaces.cli.manage keygen`. Store it securely as
`OPENSCOPE_SECURITY_KEY`, shared by API instances and the mail worker. Never commit it,
log it or use the deterministic browser-test key in a real deployment. Back it up: losing
it makes enrolled authenticators and pending encrypted mail undecryptable. Key rotation
and re-encryption tooling are not implemented. Missing/invalid keys fail identity actions
closed; removing a key is not an MFA bypass.

Verification/invitations/recovery require:

| Environment setting | Purpose |
|---|---|
| `OPENSCOPE_PUBLIC_URL` | Canonical **HTTPS** UI URL, not an untrusted request Host |
| `OPENSCOPE_SMTP_HOST` | SMTP relay |
| `OPENSCOPE_SMTP_PORT` | Default 587 |
| `OPENSCOPE_MAIL_FROM` | Verified sender |
| `OPENSCOPE_SMTP_USERNAME`, `OPENSCOPE_SMTP_PASSWORD` | Relay credentials if required |
| `OPENSCOPE_SMTP_STARTTLS` | Default 1, certificate verification enabled |
| `OPENSCOPE_SECURITY_KEY` | Encryption for MFA secrets and pending mail bodies |

Identity mail is queued transactionally, not sent inside login/registration requests.
Schedule `python -m openscope.interfaces.cli.manage deliver-mail` periodically. The worker uses atomic
leases, bounded retries, expiry checks and body erasure after delivery. Delivery may be
at-least-once; action links remain single-use. Monitor sent/failed counts and operate a
retention policy. No worker starts silently in the API.

Recovery tokens expire in 15 minutes, verification/activation in 24 hours. New same-purpose
actions invalidate previous tokens. Action tables store token hashes; full mail is encrypted
until delivery/expiry. Links use URL fragments rather than HTTP query strings. The recovery
page clears the fragment from browser history after reading. Generic 202 responses do not
reveal whether an eligible account exists.

Use HTTPS and keep secure cookies on. For local HTTP only, explicitly set
`OPENSCOPE_COOKIE_SECURE=0`. Keep proxy trust/CORS narrow. Do not log identity request bodies,
passwords, codes, secrets or email links. Strict cookies intentionally do not support
cross-site embedded authenticated use.

## Trusted provisioning and activation

No public bootstrap HTTP endpoint exists. A trusted operator verifies an administrator's
email ownership out of band, then runs:

```sh
python -m openscope.interfaces.cli.manage provision --email admin@example.org --workspace 'Example'
```

The password is prompted without echo, not passed on the command line. The command creates
a verified admin and records an operator-provisioning event. This is an explicit operator
attestation, not a claim that the server independently verified the mailbox.

```sh
export OPENSCOPE_STATIC_DIR=web/dist/web/browser
uvicorn openscope.interfaces.api.app:app --host 0.0.0.0 --port 8000
```

Sign in at `/account`, then enroll an authenticator at `/security`. TOTP setup expires after
five minutes. Secrets are encrypted at rest. Ten random recovery codes are shown once and
hashed thereafter. Used TOTP time steps and recovery codes cannot be replayed. Versioning
and PostgreSQL row locks guard concurrent reuse. Enrollment revokes old password-only
sessions and issues a new MFA-authenticated session.

Admins invite members from `/account` using email + role, not a shared initial password.
The member receives a single-use activation link, sets a password, verifies email and
then enrolls MFA. Viewers can secure/recover their own accounts without gaining workspace
write access. `auditor` is read-only exactly like `viewer`, and is the role to invite for an
assurance provider; only `admin` can close a reporting period
([assurance pack](ASSURANCE_PACK.md)). The compatibility admin member-creation API also requires activation under
the default verification policy.

Optional public sign-up (`OPENSCOPE_REGISTRATION_ENABLED=1`) creates an unverified account,
queues verification and does not issue a login cookie. Leave it disabled for controlled
provisioning. Migrated accounts are not silently marked verified; configure delivery and
request verification at `/recover` before signing in.

## Recovery, revocation and audit

- `/recover` handles verification, activation and password recovery.
- Reset never disables MFA: enrolled users must supply an authenticator or unused recovery
  code as well as the email action. Losing both device and all recovery codes is deliberately
  not bypassable by email; a trusted, audited organizational support procedure is needed.
- Password changes/resets, MFA enrollment/disabling, sign-out-all and member deactivation
  revoke sessions. MFA replacement requires password plus a second factor.
- Disabling MFA under a mandatory policy locks private data until re-enrollment.
- `/security` shows sessions and provides password/MFA/revocation controls.
- Admin-only `/api/auth/events` returns the most recent 200 workspace security events without
  secrets. `POST /api/auth/members/{id}/disable` deactivates another same-workspace member;
  administrators cannot disable themselves.

## Verified controls and remaining limits

Run `pytest tests/integration/identity` for targeted identity checks. For real
PostgreSQL tests, set an **isolated test owner** URL in
`OPENSCOPE_TEST_POSTGRES_OWNER`, then run
`pytest tests/integration/infrastructure/persistence/test_postgres_isolation.py`.
The fixtures create/drop random test schemas and restricted roles: never point them
at a customer database. CI includes a dedicated PostgreSQL 17 job. From `web/`, run
`E2E_MODE=workspace npx playwright test` using the shared configuration. Targeted
checks do not replace the full acceptance gates in [the contributor guide](../CONTRIBUTING.md).

SMTP tests use a controlled fake transport to verify queueing, TLS invocation, delivery and
body erasure; no real provider credentials/inbox were available. No SSO, WebAuthn/passkeys,
phishing-resistant MFA, key-rotation UI, external security-log sink or independent
penetration test is claimed. TOTP is useful MFA, not phishing-resistant MFA. These controls
must be configured and operated; passing tests does not establish enterprise certification.

## PCAF milestone migration

The versioned PCAF increment adds `pcaf_valuation_locks` as the tenth RLS-protected table.
Run the controlled owner migration and re-grant runtime DML on new tables before starting
the updated API. Restrictive UPDATE/DELETE policies keep baseline rows immutable even
though general runtime grants include DML. Do not skip migration or run as owner to get
past startup validation. See [PCAF methodology](PCAF_METHODOLOGY.md).
