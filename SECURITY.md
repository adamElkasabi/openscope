# Security policy

OpenScope is **alpha** software for carbon accounting. It ships authentication, MFA,
tenant isolation, private supplier evidence upload and XBRL export, but it is **not**
certified, penetration-tested or independently assured, and the maintainers operate no
managed service. Deploying it for confidential data is an operator responsibility; see
[identity deployment](docs/IDENTITY_DEPLOYMENT.md), the [coverage audit](docs/audit/AUDIT.md)
and [verification boundaries](docs/VERIFICATION.md).

## Supported versions

Security fixes are applied to the current development line only.

| Version | Supported |
|---|---|
| `0.15.x` (current alpha) | yes |
| `0.14.x` and earlier | no — upgrade to the current line |

The project follows no long-term-support branch. Only the tip of `main` and the current
release receive fixes.

## Reporting a vulnerability

**Do not open a public issue for a suspected vulnerability.**

Use GitHub's private vulnerability reporting on this repository: open the **Security** tab
and choose **Report a vulnerability** (or go to
<https://github.com/adamElkasabi/openscope/security/advisories/new>). That channel is
private to the maintainers and supports attachments.

Please include:

- the affected version or commit, and how the deployment is configured (public-demo mode,
  SQLite vs PostgreSQL, authentication on/off);
- the impact you believe it has — for example cross-tenant data access, authentication or
  MFA bypass, capability-link disclosure, evidence upload escape, XBRL data disclosure;
- reproduction steps or a proof of concept, and any relevant logs with secrets removed.

There is **no bug bounty**. Do not include real customer data, real supplier documents or
production credentials in a report; use an isolated instance and synthetic files.

## What to expect

- Acknowledgement on a best-effort basis, normally within seven days.
- A private assessment and, when a fix is warranted, a patch on the development line with
  credit in the advisory unless you ask to remain anonymous.
- Coordinated disclosure: we ask for up to 90 days before public detail, and will agree a
  shorter window where a fix is already available. If the report is not accepted as a
  vulnerability we will say so and explain why rather than staying silent.

## Testing rules

Only test against instances you own or operate. Do not run scans, fuzzing, malware uploads
or load tests against a shared public demo, and never against someone else's deployment.
The public demo is intentionally shared sample data and offers no confidentiality.

## In scope

- The Python API and engine (`src/openscope`), including authentication, sessions, MFA,
  recovery, provisioning, throttles and PostgreSQL RLS.
- The supplier portal: capability links, quarantined uploads, scanning boundary, delivery
  outbox, review history and inventory incorporation.
- The Angular dashboard (`web/`) and the published container image.
- Data-integrity issues with a security consequence, such as an unauthenticated tenant
  write, tenant-id confusion, or a disclosure route that ignores readiness blockers.

## Out of scope

- Accounting-methodology disagreements and coverage gaps already documented in
  [methodology](docs/methodology.md), [PCAF](docs/PCAF_METHODOLOGY.md),
  [supplier](docs/SUPPLIER_ENGAGEMENT.md) and [XBRL](docs/XBRL_CONTROLS.md) controls.
- Third-party components and data: Arelle, ClamAV, SMTP providers, AIB/DESNZ/EEA/EPA
  datasets. Report those upstream. Known npm development-only advisories are recorded in
  [verification](docs/VERIFICATION.md).
- Deployment misconfiguration the docs warn against, such as serving with a database owner
  or superuser role, disabling authentication outside the public demo, exposing the
  container directly while trusting arbitrary `X-Forwarded-For` headers, or running the
  public demo with confidential data.
- Missing hardening that is explicitly listed as an operator responsibility (antivirus
  currency, key management, backups, gateway rate limits, TLS termination).

## Hardening checklist before exposing an instance

1. Run [the identity guide](docs/IDENTITY_DEPLOYMENT.md) end to end: stable
   `OPENSCOPE_SECURITY_KEY`, HTTPS `OPENSCOPE_PUBLIC_URL`, `OPENSCOPE_COOKIE_SECURE=1`,
   closed registration, verified email and MFA required.
2. Use PostgreSQL with a migration owner and a separate `NOBYPASSRLS` runtime role; never
   serve as the owner.
3. Put the service behind a reverse proxy or platform router and keep the default
   `--proxy-headers` trust limited to that proxy.
4. Run the mail and evidence-scan workers on a schedule, with current signatures.
5. Test backup and recovery, and keep the security key outside the database backup.
