# Verification results

Baseline: `872a6e2e57eb5c35a5f38504ae7595b6ef37bc47` (upstream v0.13.0).
Implementation checked locally on 10 December 2026.

| Check | Result |
|---|---|
| Original Python baseline | 168 passed before implementation |
| Complete Python suite after implementation | **200 passed** |
| Ruff lint and formatting | Passed |
| Strict mypy, 43 source files | Passed |
| Angular production build | Passed |
| Angular/Vitest unit tests | **13 passed** |
| Existing Playwright desktop/accessibility/mobile suite | **27 passed** |
| New authenticated workspace browser workflow | **1 passed** |
| Generated OpenAPI + TypeScript schemas | Regenerated |
| Prettier source formatting | Passed |
| Official EFRAG taxonomy, Arelle 2.48.1 sample validation | No XBRL/schema error codes; 883 expected informational missing-disclosure messages |

## What the new tests actually exercise

- Exact PCAF known-answer calculations; all seven denominator choices; cap behavior;
  negative/nonfinite/excessive values; zero exposure; duplicate IDs; weighted data quality;
  missing Scope 3 versus measured zero; exposure coverage.
- XML entity escaping; correct concepts, periods and units; exact rounded fact values;
  duplicate period suppression; conflicting-period rejection; invalid years and framework;
  missing entities and nonfinite facts.
- Authentication lifecycle: registration/login/logout, expired and revoked sessions, Secure
  HttpOnly SameSite cookies, viewer write denial, admin-only member provisioning, closed
  registration, origin validation, conflicting demo/auth modes.
- Cross-tenant inventory, line, classification, audit, comparative, portfolio and supplier
  access denial. Independent supplier memory with the same supplier key in two workspaces.
- Reviewer identity cannot be forged in authenticated classification review.
- Supplier invitation creation, unauthenticated external access by capability, input
  validation, submission locking, changes requested, resubmission, acceptance, review
  identity, revoked/expired/invalid tokens and token absence from internal lists.
- Additive historical database migration can run twice and preserves legacy ownership.
- Browser: real cookies and forms, separate supplier browser context, PCAF save/reload,
  XBRL download, acceptance, second-workspace isolation and logout.

## Limitations and evidence interpretation

- The XBRL module deliberately tags four core E1-6 numeric metrics. It is **not a complete
  ESRS/ESEF filing**. Arelle's informational missing-disclosure messages are expected and
  are not suppressed to imply completeness. See `docs/XBRL_VALIDATION.json` and the
  reproducible `examples/esrs_sample.xbrl`.
- PCAF implements supplied-data attribution, not every estimation option or certification.
- Auth is opt-in for legacy compatibility. Use HTTPS and `OPENSCOPE_AUTH_ENABLED=1` for
  private workspaces. The running preview is intentionally a **shared public demo**, not
  a private authenticated environment. Do not upload confidential data to the preview.
- No mail transport, MFA/SSO, password recovery or independent penetration test is claimed.
- SQLite was tested. PostgreSQL-specific operational behavior was not exercised.
- No Docker daemon test or GitHub-hosted CI run was performed in this environment.

See `docs/ENTERPRISE_FEATURES.md` for setup, method boundaries and verification commands.
