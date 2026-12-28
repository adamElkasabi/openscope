# Assurance pack, slice 1: locked periods, restatements, auditor access

This documents what shipped with the first assurance slice and the exact limits of it.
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

`POST /api/periods/{year}/lock` takes `{"note": "..."}` (max 500 characters) and answers
`201` with `{year, actor, note, created_at}`.

`POST /api/inventories` accepts `restatement_reason` (max 500 characters):

- closed year without a reason → `409`, and the message names the field;
- reason supplied for a year that was never closed → `400` (a silent no-op would be worse);
- closed year with a reason → the inventory is created and one restatement row records
  `year`, `original_inventory_id` (the newest inventory in that year before this one, if
  any), `replacement_inventory_id`, `reason` and `actor`.

`GET /api/periods` returns:

```json
{
  "locks": [{"year": 2025, "actor": "admin@example.com", "note": "Board signed off", "created_at": "..."}],
  "restatements": [{"year": 2025, "original_inventory_id": 4, "replacement_inventory_id": 7,
                    "reason": "Meter reading correction", "actor": "admin@example.com",
                    "created_at": "..."}]
}
```

## Storage and immutability

Two tenant-owned tables were added, bringing the RLS-covered set to **seventeen** tables
([identity and deployment](IDENTITY_DEPLOYMENT.md)):

- `period_locks` — `id`, `tenant_id`, `year`, `actor`, `note`, `created_at`, unique on
  `(tenant_id, year)`;
- `restatements` — `id`, `tenant_id`, `year`, `original_inventory_id` (nullable, no FK:
  the superseded inventory may already be gone), `replacement_inventory_id` (FK to
  `inventories.id`, `ON DELETE CASCADE`), `reason`, `actor`, `created_at`.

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
  closed year, restatement row contents, unlocked years still deletable, and `auditor`
  reading `/api/periods` while being refused a lock write.
- Frozen contract fixtures were updated deliberately, not re-captured from the new code:
  `routing-composition-before.json.gz` gains the two paths, the four schemas and the one
  form field (see the delta note in its `.md`), and `persistence-foundations-before.json.gz`
  gains the two tables, their indexes, the RLS statements and the tenant-table list. Every
  pre-existing expectation in both fixtures is byte-identical to the original capture.

## Deliberate limits of this slice

- **Evidence is pinned per inventory, not per figure.** Each result line already carries the
  factor id, source, status, GWP set and data-quality score, but not the factor-file hash or
  the methodology version at calculation time. That is the next slice.
- **No preparer/approver segregation.** Any admin can close a year; there is no second-person
  rule and no segregation between the person who prepared a figure and the person who
  approves it.
- **No auditor export bundle.** An auditor can read the API; there is no packaged evidence
  download for an assurance provider.
- **Methodology versioning is unchanged.** Factor and methodology versions are not stored
  on the lock, so "which method was in force when the year closed" is only recoverable from
  the lines themselves.
- **Erasure requests inside a closed year** are refused rather than redacted: closing a year
  is a durability commitment, and a redaction workflow does not exist yet.
