# Group consolidation: entities, a year's roll-up, hierarchy and elimination

A group files one number from several inventories. This feature gives the workspace a
registry of reporting entities, a roll-up of one year that refuses to hide the things that
make a consolidated number wrong — sites nobody mapped, the same activity filed twice, and
purchases the group made from itself — and a hierarchy total per parent entity.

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
| `eliminations` | Scope 3 lines bought from another registered entity, with buyer and counterparty |
| `eliminated_tco2e` | the intercompany tonnage removed from the group figure |
| `group_tco2e` | **the reported group figure**: `total_tco2e` minus `eliminated_tco2e` |
| `hierarchy` | per entity: `own_tco2e`, and `subtree_tco2e` including every descendant |
| `inventory_ids` | every inventory the roll-up consumed |

**Scope 2 is never added twice.** Where one inventory has both a location-based and a
market-based line for the same site, only the market-based line counts — the same rule the
single-inventory total uses. This is why `total_tco2e` equals the inventory total rather than
the naive sum of every line.

**Hierarchy totals add up the tree.** `parent_code` is walked to produce `subtree_tco2e`, so a
holding that owns no activities of its own reports `own_tco2e: 0` and the full group figure as
its subtree. The walk is cycle-safe even if a cycle ever reached the registry.

**Intercompany purchases are eliminated from the group figure.** A **Scope 3** line whose
supplier matches another registered entity — by code or by name, case-insensitively — is an
internal transaction: the seller's emissions are already inside the group, so counting the
buyer's purchase too would double count. Those lines appear in `eliminations` with the buyer
(`entity_code`, `null` when the buyer's site maps to no entity) and the counterparty, and are
subtracted into `group_tco2e`. Scope 1 and 2 lines are never eliminated: that combustion is
physical consumption inside the boundary, whichever group company sold the fuel. A purchase
from the buying entity itself is treated as a mapping error and left in the total.

**Duplicates are reported, not removed.** Two inventories in the same year that carry the
same `activity_id` are a double-count risk; the roll-up keeps them in the total and lists
them, so the number always agrees with the lines behind it. Removing them would need a
decision about which filing wins, and that decision belongs to a person.

## What this is not

- **No elimination of sold emissions.** Elimination is driven by the buyer's `supplier`
  string. There is no revenue/quantity matching against the seller's Scope 1/2, and no
  elimination journal, so the seller's lines stay in the group figure as filed.
- **No counterparty registry beyond entities.** Supplier names that do not match a registered
  entity code or name are not eliminated, even if they are group companies.
- **No base-year policy.** [Recalculation](ASSURANCE_PACK.md) re-runs one inventory at a time;
  a "restate every year back to the base year" run does not exist.
- **No entity lifecycle.** No rename, merge, split or deactivation beyond `active_*_year`;
  ownership changes mid-year need two entities and a mapping that this slice does not have.
- **No consolidation adjustments or journals.** Only the evidence already in inventories.

## Test evidence

- `tests/unit/workspace/test_consolidation_rules.py` — code case-uniqueness, parent kind and
  existence, malformed codes, inverted year bounds, active-year filtering, unmapped and blank
  sites, duplicate detection, the Scope 2 rule, hierarchy sums through grandchildren, and
  elimination (name and code matching, Scope 1/2 left alone, self-purchases and unknown
  suppliers left alone, buyer without an entity).
- `tests/integration/interfaces/api/test_consolidation_http.py` — registration, 409s for the
  three refusal reasons, listing order, a real demo ledger rolled up (entity totals, unmapped
  `(no site)`/`Fleet`, scope totals summing to the total), duplicates appearing when the same
  ledger is filed twice, hierarchy totals, intercompany elimination against the group hauler
  (mapped and unmapped buyers), and an empty year.

The entity table is RLS-covered like every other tenant table (18 in total), so a
consolidation can only ever see its own tenant's entities and inventories.
