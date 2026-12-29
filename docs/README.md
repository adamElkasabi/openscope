# Documentation

OpenScope remains alpha. Start with the [project overview](../README.md), then use
these guides for the current architecture, controls and operating boundaries.
Historical milestones explain decisions; they are not current acceptance evidence.

## Use and methodology

- [Worked case study](case-study.md) — a fictional ledger-to-disclosure workflow.
- [Accounting methodology](methodology.md) — factors, units and reporting boundaries.
- [Spend classification](classification.md) — review and audit workflow.
- [PCAF methods and limits](PCAF_METHODOLOGY.md).
- [Supplier operations and limits](SUPPLIER_ENGAGEMENT.md).
- [XBRL version, validation and completeness controls](XBRL_CONTROLS.md).
- [Assurance pack](ASSURANCE_PACK.md) — locked periods, restatements and the auditor role.
- [Competitive gaps](COMPETITIVE_GAPS.md) — what comparable products ship, ranked, with
  acceptance criteria.
- [Group consolidation](CONSOLIDATION.md) — entity registry, a year's roll-up, and what it
  refuses to hide.
- [Feature overview](ENTERPRISE_FEATURES.md) and [coverage audit](audit/AUDIT.md).

## Operate safely

- [Identity and private deployment](IDENTITY_DEPLOYMENT.md) — provisioning, MFA,
  runtime roles, RLS, migrations, delivery and residual risks.
- [Container hosting and public-demo mode](deployment.md) — public samples are not
  private workspaces; no live deployment of this fork is advertised.
- [Security policy](../SECURITY.md) — supported versions, private vulnerability reporting
  and the hardening checklist before exposing an instance.
- [License](../LICENSE) and [third-party notices](../NOTICE).

## Develop and verify

- [Contributor guide](../CONTRIBUTING.md) — setup, test ownership and commands.
- [Verification](VERIFICATION.md) — pinned results, current acceptance and history.
- [Web development](../web/README.md) — feature ownership and browser modes.
- [Architecture decision](adr/0001-target-architecture.md).
- [Architecture closure checklist](refactoring/COMPLETION_CHECKLIST.md).
- [Step 13 compatibility removal](refactoring/STEP13_CLOSURE.md).
- [Step 15 test/harness/lifecycle closure](refactoring/STEP15_CLOSURE.md).
- [Evidence policy](refactoring/EVIDENCE_POLICY.md).
- [Changelog](../CHANGELOG.md) and [roadmap](../ROADMAP.md).

The files under `refactoring/` are milestone ledgers. Their recorded paths, counts
and hosted-run references apply to those revisions; prefer the contributor guide
and the source tree for current commands and owners.
