# Group consolidation, slice 1: entities and a year's roll-up

A group files one number from several inventories. This slice gives the workspace a registry
of reporting entities and a roll-up of one year that refuses to hide the two things that
make a consolidated number wrong: sites nobody mapped, and the same activity filed twice.

The ranked context is in [competitive gaps](COMPETITIVE_GAPS.md); period closure,
restatements and per-figure evidence are in the [assurance pack](ASSURANCE_PACK.md).

## Entities

`POST /api/entities` registers one entity:

```json
{"code": "DE01", "name": "Berlin plant", "kind": "legal_entity",
 "parent_code": "HOLD", "active_from_year": 2019, "active_to_year": null}
```

Rules, enforced in `workspace/application/consolidation.py`:

- `code` is 1–64 characters of letters, digits, dot, underscore or dash, unique per tenant
  **regardless of case** (`DE01` and `de01` are the same entity);
- `name` must be non-blank;
- `kind` is `legal_entity` or `site`;
- `parent_code`, when given, must already exist and be a `legal_entity`;
- `active_from_year` ≤ `active_to_year`, both within 1900–2200 when present.

Entities are **create-only** in this slice: there is no update or delete endpoint, so a code
that has been used in a filed year cannot be re-purposed or silently renamed. `GET
/api/entities` lists them by code, with the registering operator.

`code` is matched against the `site` value on each activity row, case-insensitively. That is
the whole mapping: no separate mapping table, no per-inventory overrides.

## The roll-up

`GET /api/consolidation/{year}` answers with:

| Field | Meaning |
| --- | --- |
| `total_tco2e` | the year's total, after the Scope 2 rule below |
| `by_scope` | Scope 1/2/3 totals |
| `by_entity` | total per **active** entity; entities outside their active years are absent |
| `sites` | per site: entity code, tCO2e and line count |
| `unmapped_sites` | sites with no active entity, plus `(no site)` for blank rows |
| `unmapped_tco2e` | how much of the total could not be attributed to an entity |
| `duplicates` | activity ids filed in more than one inventory of the same year, with the inventories |
| `duplicate_tco2e` | the value at risk from those duplicates |
| `inventory_ids` | every inventory the roll-up consumed |

**Scope 2 is never added twice.** Where one inventory has both a location-based and a
market-based line for the same site, only the market-based line counts — the same rule the
single-inventory total uses. This is why `total_tco2e` equals the inventory total rather than
the naive sum of every line.

**Duplicates are reported, not removed.** Two inventories in the same year that carry the
same `activity_id` are a double-count risk; the roll-up keeps them in the total and lists
them, so the number always agrees with the lines behind it. Removing them would need a
decision about which filing wins, and that decision belongs to a person.

## What this is not

- **No intercompany elimination.** Eliminating an intercompany sale needs counterpart
  transactions keyed to a customer/supplier entity; activity rows carry a supplier *name* only.
- **No hierarchy arithmetic.** `parent_code` is recorded and validated, but totals are not
  aggregated up the tree: `by_entity` is per registered code, so a parent entity with no
  activities of its own reports `0`.
- **No base-year policy.** [Recalculation](ASSURANCE_PACK.md) re-runs one inventory at a time;
  a "restate every year back to the base year" run does not exist.
- **No entity lifecycle.** No rename, merge, split or deactivation beyond `active_*_year`;
  ownership changes mid-year need two entities and a mapping that this slice does not have.
- **No consolidation adjustments or journals.** Only the evidence already in inventories.

## Test evidence

- `tests/unit/workspace/test_consolidation_rules.py` — code case-uniqueness, parent kind and
  existence, malformed codes, inverted year bounds, active-year filtering, unmapped and blank
  sites, duplicate detection, and the Scope 2 rule.
- `tests/integration/interfaces/api/test_consolidation_http.py` — registration, 409s for the
  three refusal reasons, listing order, a real demo ledger rolled up (entity totals, unmapped
  `(no site)`/`Fleet`, scope totals summing to the total), duplicates appearing when the same
  ledger is filed twice, and an empty year.

The entity table is RLS-covered like every other tenant table (18 in total), so a
consolidation can only ever see its own tenant's entities and inventories.
