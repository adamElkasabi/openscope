# Step 12a — feature-owned HTTP DTOs

This gate moves **existing transport contracts**, not accounting policy or router
orchestration. Steps **12b configuration/middleware** and **12c thin feature routers
and composition root** remain independently gated. No database migration, new
accounting method, additional supported coverage or frontend change is included.

## Consumed ownership

Canonical classes now live in `src/openscope/interfaces/api/schemas/`:

| Feature module | Existing DTOs |
|---|---|
| `metadata.py` | `CategoryOut`, `Meta` |
| `factors.py` | `FactorOut`, `FactorPage` |
| `inventory.py` | `CategoryTotal`, `Hotspot`, `QualityBucket`, `MethodTotal`, `LineError`, `Totals`, `Analytics`, `InventoryOut`, `InventoryDetail`, `LineOut` |
| `classification.py` | `RunOut`, `RunLineOut`, `ReviewIn`, `AuditOut`, `ExportIn`, `ExportOut` |
| `workspace.py` | `DemoOut` |
| `planning.py` | `PathwayLeverOut`, `PathwayGroupOut`, `TargetMilestoneOut`, `TargetOut`, `LeverContributionOut`, `TargetsOut`, `PathwayOut` |
| `disclosure.py` | `DisclosureRowOut`, `DisclosureCheckOut`, `DisclosureOut` |
| `identity.py` | `EmailIn`, `Credentials`, `Register`, `MemberIn`, `InviteIn`, `PasswordIn`, `ChangePassword`, `CodeIn`, `TokenIn`, `ResetIn` |
| `supplier_engagement.py` | `Model`, `SupplierInvite`, `Delivery`, `SupplierSubmission`, `SupplierReview` |
| `supplier_allocation.py` | `Allocation`, `Apply`, `Reverse` |
| `xbrl.py` | `XbrlOptions` |

That is **50 models**, including the existing supplier base `Model`. Existing
versioned PCAF library contracts remain in `pcaf/schemas/v1.py` and `v2.py`; they
are not duplicated into an HTTP-only package. Domain/application model contracts
are likewise not relabeled as HTTP DTOs.

`api/app.py` and the temporary `api/service.py` DTO projections now import their
specific feature owners, not the old schema barrel. Auth, supplier and XBRL route
annotations consume the same native classes through direct imports. Management
credentials and the supplier store annotation also import native DTOs. The package
initializers are docstring-only: no eager barrel, engine creation, middleware,
settings reads, service creation or router assembly is introduced there.

The DTO modules import Pydantic/typing/date types and only the demonstrated pure
feature policies/catalog. No API handlers, settings, Service, application use
cases, SQLAlchemy, security adapters or persistence are imported. The planning
`TargetsOut.checks` reference explicitly imports the native disclosure contract;
it no longer depends on a later definition in a large shared module.

## Preserve the contracts, not just their class names

- Field order, required/optional distinctions, nullable fields without defaults,
  mutable defaults and factories, literal choices, date/time types, constraints,
  extra-field behavior, coercion and model-validator error ordering are retained.
- Supplier engagement text permits one trimmed character; allocation text still
  requires **ten**. They deliberately remain separate aliases.
- Submission finite/nonnegative amounts, explicit-period/boundary checks and
  duplicate evidence diagnostics remain the original checks. Allocation does not
  acquire an extra transport-level period-order validator.
- `FILE_COUNT_LIMIT = 10` has one pure policy owner at
  `suppliers/domain/evidence_policy.py`, consumed by both submission validation and
  the existing upload composition. The historical export and its live patch seam
  remain until final composition/deletion; no upload quota semantics are changed.
- Identity email validation calls the existing canonical `normalize_email` policy.
  The old architecture assertion follows that validator to its actual owner;
  there is no dead policy call left in auth to satisfy the test.
- XBRL options retain the same catalog taxonomy default and validation rules.
- No class docstrings are added where they would introduce new JSON-schema
  descriptions. The existing `TargetsOut` class description is retained exactly.
  Validator method/module documentation is schema-safe. CI adds an ANN and
  module/method/package-documentation gate for the new interface package, without
  weakening the existing strict D/ANN gate or adding suppressions. D101 is not
  newly imposed on frozen description-less transport contracts.

## Genuine pre-edit references

Before production edits, capture asserted accepted 11c HEAD
`ba2923ebe37eebac96c3cbc56fe042f15b6f567b` and a pristine entire `src/` tree. The
initial 612-case probe was strengthened to 639 while production was still pristine.
The final frozen references were independently captured and tested on Python
3.11.18, 3.12.16 and 3.13.18 before extraction. They were not regenerated from
migrated code. An independently archived pristine tree is also checked again.

The intentional source fixtures and provenance are in
`tests/integration/contracts/fixtures/http-transport-before*`. They cover both
JSON-schema modes, full signatures, historical class/instance pickles, and **639
synthetic cases through both Python and JSON validation**, including full dumps,
exclude-unset/field-set semantics and structured validation diagnostics. The
version split retains genuine Python 3.11 `typing.Annotated` representations;
it does not normalize away validation differences.

Decompressed SHA-256:

- Python 3.11: `41baa0992a88afe4232029a58f53dc299ecaad217987a5146c74d36c4043ebce`
- Python 3.12/3.13 independently identical:
  `25c0b73e92f3b6f7c9401d2f26fd11d57d80f3e6f10e4d8e2265c44ada66503a`

The bounded synthetic set supplements the pre-existing API/identity/supplier/
reporting and browser suites; it is not proof for every conceivable input or every
future Pydantic release. Expectations remain from the accepted local dependency
environment. Class `__module__` legitimately changes to its native owner; signature
comparison maps only explicitly inventoried migrated DTO qualifications. Nothing
forges ownership or changes historical expected field/error data.

## Temporary compatibility and mandatory closure

`api/schemas.py` is now explicit identity-preserving imports only. Embedded old
DTO names in auth/supplier/extensions likewise import native classes; there are
no compatibility subclasses or second implementations. Historical pickle loads
resolve to these same classes, and newly written pickles use native owners.

These aliases are **temporary**. Step 13 must migrate remaining old-import tests,
external entry guidance and consumers, explain the deliberate historical-pickle
break/migration boundary, and actually delete superseded modules/exports. This
gate does not promise permanent compatibility, delete modules prematurely, finish
configuration/middleware, thin routers or replace the temporary Service facade.

Cold-import tests reject API/HTTP/ORM/mail/crypto imports. The already-existing
root `openscope` facade still transitively loads five dataset/file package names;
they are explicitly bounded in the guard as Step 13 debt, not described as complete
import isolation. New DTOs introduce no further infrastructure imports.

## Verification ownership and evidence hygiene

New tests are already in mirrored locations:

- `integration/contracts/test_http_transport_contracts.py`: **689** frozen cases
  (50 schema/signature/pickle contracts plus 639 dual-input wire scenarios).
- `unit/interfaces/test_http_transport_dtos.py`: **9** native behavior/import-order
  checks, including default independence and split-reference resolution.
- `unit/architecture/test_http_transport_boundaries.py`: **90** native ownership,
  cold import, dependency guard/rejection, no-duplicate and consumed-import checks.

Existing test/fixture assertions are not deleted or weakened; only two ownership
assertions are updated (identity validator location and the added pure evidence
policy file). Step 15 still must close the remaining mixed flat test layout.

Raw logs, JUnit, capture/audit scripts and verification JSON live in ignored local
`.cache/verification/http-transport-dtos/` and the external delivery evidence, not
tracked run-output directories. Verification includes single-process full suites
on all three Pythons with the existing real non-owner PostgreSQL gates, frontend
format/types/unit/build/both browser suites, byte-identical generated OpenAPI and
TypeScript, factor/resource audits, installed-wheel cold imports/contracts, pristine
11c fixture checks and exact-tree delivery reconstruction. Consult the delivery
report/evidence for observed results; no hosted CI, push, Docker, deployment,
SMTP/antivirus certification or new live Arelle run is implied.

### Observed local acceptance

The final backend single-process suites each passed **4,979 tests** on Python
3.11.18, 3.12.16 and 3.13.18, with **17 real PostgreSQL cases per version** and
zero failures/errors/skips. All static/type gates, pristine 11c contracts and
installed-wheel checks passed on all three versions. Final frontend verification
passed format/types/unit/build and both browser suites (**13 / 27 / 5**), with
byte-identical generated OpenAPI/TypeScript. The independent preservation audit
checks **68** invariants and **564** other baseline files byte-for-byte.

An initial workspace-browser leg timed out on one workflow (4 passed/1 timeout),
and its diagnostic trace also reached the original 90-second deadline. Recorded
API responses succeeded; the pristine 11c comparison ran near the same budget.
After removing only completed 12a pytest temporary files from RAM-backed `/tmp`
and using native-disk browser temporary/output directories, the **entire frontend
gate** passed separately, with the affected workflow completing in 7.4 seconds.
No source/assertion/retry/deadline change was made to obtain that result. Exact
transient timing causality is not claimed proven; failure artifacts and diagnostic
traces remain evidence, not silently discarded. Python 3.13 also emitted **85
SQLite resource warnings** in the current test harness; these are recorded, not
suppressed. Remaining harness/lifecycle closure stays explicit at Step 15.
