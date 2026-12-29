# Assurance pack: locked periods, restatements, per-figure evidence, auditor access

This documents what shipped in both assurance slices and the exact limits of it.
The ranked reasoning and the remaining assurance work are in
[competitive gaps](COMPETITIVE_GAPS.md).

## What a closed year means here

A **closed year** is a reporting year the workspace has signed off. After closure:

- inventories in that year cannot be deleted (409);
- a new calculation for that year must carry `restatement_reason`, and the replacement is
  recorded against the inventory it supersedes;
- locks and restatements cannot be edited or deleted, at the ORM layer and by PostgreSQL
  policy;
- every closure and restatement names the operator (`actor`), the moment and the reason.

Nothing is frozen that ought to stay editable: locked years can still grow a *restated*
inventory, factor and methodology versions are untouched, and years that were never closed
behave exactly as before.

## HTTP surface

| Method | Path | Roles | Effect |
| --- | --- | --- | --- |
| `GET` | `/api/periods` | any authenticated role, including `viewer` and `auditor` | locks and restatements for the tenant |
| `POST` | `/api/periods/{year}/lock` | `admin` (shared mode has no roles) | closes a year once; 409 if it is already closed |
| `POST` | `/api/inventories` | writers | unchanged, plus optional `restatement_reason` |
| `DELETE` | `/api/inventories/{id}` | writers | 409 when the inventory's year is closed |
| `GET` | `/api/periods/{year}/assurance` | any read role | evidence bundle for one year, with a content digest |
| `POST` | `/api/inventories/{id}/recalculations` | writers | re-runs a stored inventory under the current factors |

`POST /api/periods/{year}/lock` takes `{"note": "..."}` (max 500 characters) and answers
`201` with `{year, actor, note, methodology_version, created_at}`. When the deployment has
identities, the operator who prepared every inventory in that year cannot close it: a second
person must approve (409 with that reason). Shared deployments have one operator by
definition, so the check does not apply there.

`POST /api/inventories` accepts `restatement_reason` (max 500 characters):

- closed year without a reason → `409`, and the message names the field;
- reason supplied for a year that was never closed → `400` (a silent no-op would be worse);
- closed year with a reason → the inventory is created and one restatement row records
  `year`, `original_inventory_id` (the newest inventory in that year before this one, if
  any), `replacement_inventory_id`, `reason` and `actor`.

`GET /api/periods` returns:

```json
{
  "locks": [{"year": 2025, "actor": "admin@example.com", "note": "Board signed off",
             "methodology_version": "openscope-accounting-2026.1", "created_at": "..."}],
  "restatements": [{"year": 2025, "original_inventory_id": 4, "replacement_inventory_id": 7,
                    "reason": "Meter reading correction", "actor": "admin@example.com",
                    "trigger": "restatement", "methodology_version": "...", "created_at": "..."}]
}
```

`trigger` is `restatement` for a figure corrected inside a closed year, and `recalculation`
for a prior year re-run under current factors (which is allowed whether or not the year was
closed).

## Per-figure evidence

Every result line stores `evidence`:

```json
{"factor_dataset": "UK Government GHG Conversion Factors ... 2025",
 "factor_record_sha256": "…", "methodology_version": "openscope-accounting-2026.1"}
```

The digest covers the factor fields that change a calculation (id, source, status, unit,
GWP basis, per-gas and pre-aggregated values, energy content, biogenic CO2, region, year),
so an assurer can re-derive it from the published factor file and compare. It is
deliberately independent of the narrative trace text. `GET /api/inventories/{id}/lines`
exposes it per line; supplier snapshots copy it, so a copy-on-write inventory keeps the
provenance of the lines it inherited.

## Recalculation (the first slice of base-year recalculation)

`POST /api/inventories/{id}/recalculations` with `{"reason": "..."}` and an optional `name`
re-runs the stored activities under the registry's current factors:

- activities come from the stored lines, not a re-upload, and derived Category 3 lines are
  dropped so a re-run cannot double count;
- the result is a **new** inventory (`source: "recalculation"`) — the filed one is untouched;
- a restatement with `trigger: "recalculation"` records the superseded inventory, the
  replacement, the reason and the actor;
- the response reports the new inventory plus `delta_tco2e` and `changed_lines` against the
  inventory it replaces.

## Assurance bundle

`GET /api/periods/{year}/assurance` returns the lock, that year's restatements, every
inventory in the year with its preparer and per-line evidence, and the methodology version.
`sha256` digests the bundle content **without** `generated_at`, so two downloads of the same
closed year produce the same digest and any change in evidence changes it.

## Storage and immutability

Two tenant-owned tables were added, bringing the RLS-covered set to **seventeen** tables
([identity and deployment](IDENTITY_DEPLOYMENT.md)), plus three additive columns on existing
tables (`inventories.created_by`, `result_lines.evidence`, and the lock/restatement columns
below; the additive-column path in `database.py` upgrades existing databases):

- `period_locks` — `id`, `tenant_id`, `year`, `actor`, `note`, `methodology_version`,
  `created_at`, unique on `(tenant_id, year)`;
- `restatements` — `id`, `tenant_id`, `year`, `original_inventory_id` (nullable, no FK:
  the superseded inventory may already be gone), `replacement_inventory_id` (FK to
  `inventories.id`, `ON DELETE CASCADE`), `reason`, `actor`, `trigger`,
  `methodology_version`, `created_at`.

Both are guarded in three independent places, mirroring the PCAF valuation baseline:

1. `TenantSession`'s `before_flush` hook raises for any update or delete of a `PeriodLock`
   or `Restatement` row (`infrastructure/persistence/sqlalchemy/sessions.py`).
2. RLS `tenant_boundary`/`tenant_access` policies plus `immutable_update`/`immutable_delete`
   restrictive policies in `rls.install`, with the composite
   `restatements_replacement_inventory_id_tenant` constraint.
3. The application layer only exposes append operations; there is no update or delete use
   case, and no route reaches the tables directly.

Schema creation uses the existing `Base.metadata.create_all` path, so a fresh database and
a development SQLite file both gain the tables without a migration step. Existing PostgreSQL
deployments need the usual owner-run `alembic`-equivalent: create both tables, then re-run
`rls.install` to attach the policies (it is idempotent).

## Roles

- `admin` — may close years. This is the first workspace operation gated on the admin role;
  the check lives in the route (`interfaces/api/routes/assurance.py`) and only applies when
  authentication is on. Shared/no-auth deployments have no roles to check.
- `auditor` — new vocabulary entry. Read-only, enforced by the same middleware gate as
  `viewer` (`interfaces/api/middleware/authentication.py`), which also covers the new
  period endpoints. An auditor can read inventories, lines, disclosures and periods, and
  cannot write anything.
- Inviting someone as `auditor` needs no code change: the identity layer stores whatever
  role string the admin sends.

## Test evidence

- `tests/integration/interfaces/api/test_assurance_periods.py` — lock once then 409, 409 on
  deleting a locked inventory, 409 without a restatement reason, 400 for a reason outside a
  closed year, restatement row contents, unlocked years still deletable, per-line evidence on
  every figure, bundle completeness and digest stability (a restatement must change the
  digest), recalculation producing a separate inventory with a `recalculation` restatement,
  and `auditor` reading `/api/periods` and the bundle while being refused a lock write.
- `tests/unit/workspace/test_assurance_rules.py` — the closure rules without a database:
  close once, preparer cannot approve, a second person closes a single-preparer year, shared
  mode is exempt, recalculation recorded without a closure, a reason is mandatory, years
  outside the supported range are refused.
- Frozen contract fixtures were updated deliberately, not re-captured from the new code:
  `routing-composition-before.json.gz` gains the two paths, the four schemas and the one
  form field (see the delta note in its `.md`), and `persistence-foundations-before.json.gz`
  gains the two tables, their indexes, the RLS statements and the tenant-table list. Every
  pre-existing expectation in both fixtures is byte-identical to the original capture.

## Deliberate limits

- **The digest is over our own projection, not a signed artefact.** `sha256` detects change;
  it does not prove authorship. Signing the bundle (and storing the signature) is not built.
- **Recalculation is a re-run, not a base-year policy.** It re-applies the current factors to
  stored activities one inventory at a time; there is no organisational hierarchy, no
  intercompany elimination and no "recalculate every year at once" run yet
  ([competitive gaps](COMPETITIVE_GAPS.md)).
- **Segregation is one rule, not a workflow.** The preparer of a year cannot also close it,
  but there is no per-datapoint owner/validator/contributor model, no approval queue and no
  second-person rule for individual figures.
- **Auditors get an API, not an account lifecycle.** An `auditor` can be invited and is
  read-only; there is no time-boxed auditor seat, engagement scoping or watermarking.
- **The bundle is JSON.** No XBRL/iXBRL export of the closed year, and no packaging of the
  original uploads or supplier evidence into one archive.
- **Erasure requests inside a closed year** are refused rather than redacted: closing a year
  is a durability commitment, and a redaction workflow does not exist yet.
- **Methodology version is a constant.** `openscope-accounting-2026.1` is recorded, and it
  must be bumped by hand whenever calculation semantics change; nothing enforces the bump.
