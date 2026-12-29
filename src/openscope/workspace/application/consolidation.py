"""Group consolidation: entity registry rules and a year's roll-up, without ORM or HTTP.

A group reports one number, but the workspaces here hold several inventories. This module
answers "what does the group emit in year Y, by entity?" by mapping each activity's ``site``
to a registered entity, and it refuses to hide the two things that make a roll-up wrong:
sites nobody mapped, and the same activity filed in more than one inventory.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from openscope.workspace.application.errors import Conflict
from openscope.workspace.application.ports import EntityRow, EntityStore, InventoryRow, ResultLine

ENTITY_KINDS = ("legal_entity", "site")
_CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


@dataclass(frozen=True)
class EntityDraft:
    """A requested entity, before it is validated against the registry."""

    code: str
    name: str
    kind: str = "legal_entity"
    parent_code: str | None = None
    active_from_year: int | None = None
    active_to_year: int | None = None


@dataclass(frozen=True)
class SiteTotal:
    """One site's contribution to the group total."""

    site: str
    entity_code: str
    tco2e: float
    lines: int


@dataclass(frozen=True)
class Duplicate:
    """An activity id filed in more than one inventory of the same year."""

    activity_id: str
    inventory_ids: tuple[int, ...]
    tco2e: float


@dataclass(frozen=True)
class Elimination:
    """An activity bought from another registered entity, so it cannot count twice."""

    activity_id: str
    supplier: str
    counterparty_code: str
    entity_code: str | None
    tco2e: float
    scope: int


@dataclass(frozen=True)
class EntityTotal:
    """One entity's own tonnage and the tonnage of everything below it."""

    code: str
    own_tco2e: float
    subtree_tco2e: float


@dataclass(frozen=True)
class Consolidated:
    """One year's group roll-up with its unmapped and duplicated evidence."""

    year: int
    total_tco2e: float
    by_scope: dict[int, float] = field(default_factory=dict)
    by_entity: dict[str, float] = field(default_factory=dict)
    sites: tuple[SiteTotal, ...] = ()
    unmapped_sites: tuple[str, ...] = ()
    unmapped_tco2e: float = 0.0
    duplicates: tuple[Duplicate, ...] = ()
    duplicate_tco2e: float = 0.0
    eliminations: tuple[Elimination, ...] = ()
    eliminated_tco2e: float = 0.0
    group_tco2e: float = 0.0
    hierarchy: tuple[EntityTotal, ...] = ()
    inventory_ids: tuple[int, ...] = ()


def _clean_code(code: str) -> str:
    text = code.strip()
    if not _CODE.match(text):
        raise Conflict(
            "An entity code must be 1-64 characters of letters, digits, dot, underscore or dash"
        )
    return text


def _clean_year(value: int | None, label: str) -> int | None:
    if value is None:
        return None
    if not 1900 <= value <= 2200:
        raise Conflict(f"{label} {value} is outside the supported reporting years")
    return value


def create(store: EntityStore, draft: EntityDraft, *, actor: str = "") -> EntityRow:
    """Validate one entity against the registry and commit it.

    Codes are unique per tenant regardless of case, a parent must already exist and be a
    legal entity, and an entity cannot be its own ancestor.
    """
    code = _clean_code(draft.code)
    name = draft.name.strip()
    if not name:
        raise Conflict("An entity needs a name")
    if draft.kind not in ENTITY_KINDS:
        raise Conflict(f"Entity kind must be one of {', '.join(ENTITY_KINDS)}")
    active_from = _clean_year(draft.active_from_year, "active_from_year")
    active_to = _clean_year(draft.active_to_year, "active_to_year")
    if active_from is not None and active_to is not None and active_from > active_to:
        raise Conflict("active_from_year must not be after active_to_year")

    existing = {row.code.casefold(): row for row in store.entities()}
    if code.casefold() in existing:
        raise Conflict(f"Entity '{code}' already exists")
    parent = (draft.parent_code or "").strip() or None
    if parent is not None:
        parent_row = existing.get(parent.casefold())
        if parent_row is None:
            raise Conflict(f"Parent entity '{parent}' does not exist")
        if parent_row.kind != "legal_entity":
            raise Conflict("Only a legal entity can be a parent")
    row = store.create(
        code=code,
        name=name,
        kind=draft.kind,
        parent_code=parent,
        active_from_year=active_from,
        active_to_year=active_to,
        created_by=actor,
    )
    store.commit()
    return row


def _active(row: EntityRow, year: int) -> bool:
    start, end = row.active_from_year, row.active_to_year
    return (start is None or start <= year) and (end is None or year <= end)


def consolidate(
    entities: Sequence[EntityRow], inventories: Sequence[InventoryRow], year: int
) -> Consolidated:
    """Roll one year's inventories up by entity, reporting what cannot be rolled up.

    Totals use the same Scope 2 rule as a single inventory: where an inventory has both a
    location-based and a market-based line for one site, only the market-based one counts, so
    a roll-up never adds two methods together. Nothing is silently dropped otherwise: sites
    that match no active entity land in ``unmapped_sites``, and an activity id filed in two
    inventories of the same year is reported as a duplicate.
    """
    mapping: Mapping[str, EntityRow] = {
        row.code.casefold(): row for row in entities if _active(row, year)
    }
    by_site: dict[str, list[float]] = {}
    by_entity: dict[str, float] = {}
    by_scope: dict[int, float] = {}
    unmapped: dict[str, float] = {}
    seen: dict[str, list[int]] = {}
    duplicate_value: dict[str, float] = {}
    effective: list[tuple[ResultLine, str, float, int]] = []
    inventory_ids: list[int] = []
    total = 0.0

    for inventory in inventories:
        inventory_ids.append(inventory.id)
        market_sites = {
            (line.result.get("site") or "").strip()
            for line in inventory.lines
            if int(line.result.get("scope", 0)) == 2
            and line.result.get("scope2_method") == "market_based"
        }
        for line in inventory.lines:
            scope_value = int(line.result.get("scope", 0))
            if (
                scope_value == 2
                and line.result.get("scope2_method") == "location_based"
                and (line.result.get("site") or "").strip() in market_sites
            ):
                continue  # the same site already reports market-based electricity
            tco2e = float(line.result["co2e_kg"]) / 1000
            scope = int(line.result["scope"])
            total += tco2e
            by_scope[scope] = by_scope.get(scope, 0.0) + tco2e
            site = (line.result.get("site") or "").strip()
            entity = mapping.get(site.casefold()) if site else None
            if entity is None:
                key = site or "(no site)"
                unmapped[key] = unmapped.get(key, 0.0) + tco2e
            else:
                by_entity[entity.code] = by_entity.get(entity.code, 0.0) + tco2e
                bucket = by_site.setdefault(site, [0.0, 0.0])
                bucket[0] += tco2e
                bucket[1] += 1
            seen.setdefault(line.activity_id, []).append(inventory.id)
            if len(seen[line.activity_id]) == 2:
                duplicate_value[line.activity_id] = tco2e
            supplier = (line.activity.get("supplier") or line.result.get("supplier") or "").strip()
            if supplier:
                effective.append((line, supplier, tco2e, scope))

    counterparties: dict[str, str] = {}
    for row in entities:
        counterparties[row.code.casefold()] = row.code
        counterparties.setdefault(row.name.strip().casefold(), row.code)

    eliminations_list: list[Elimination] = []
    for line, supplier, value, scope in effective:
        if scope != 3:
            continue  # only purchased goods and services can be internal to the group
        counterparty = counterparties.get(supplier.casefold())
        if counterparty is None:
            continue
        site = (line.result.get("site") or "").strip()
        buyer = mapping[site.casefold()].code if site.casefold() in mapping else None
        if buyer == counterparty:
            continue  # a purchase from yourself is a mapping error, not an elimination
        eliminations_list.append(
            Elimination(
                activity_id=line.activity_id,
                supplier=supplier,
                counterparty_code=counterparty,
                entity_code=buyer,
                tco2e=value,
                scope=scope,
            )
        )
    eliminations = tuple(eliminations_list)
    eliminated = round(sum(row.tco2e for row in eliminations), 6)

    duplicates = tuple(
        Duplicate(
            activity_id=activity_id,
            inventory_ids=tuple(ids),
            tco2e=duplicate_value.get(activity_id, 0.0),
        )
        for activity_id, ids in sorted(seen.items())
        if len(ids) > 1
    )
    sites = tuple(
        SiteTotal(
            site=site,
            entity_code=mapping[site.casefold()].code,
            tco2e=round(values[0], 6),
            lines=int(values[1]),
        )
        for site, values in sorted(by_site.items())
    )
    for row in mapping.values():
        by_entity.setdefault(row.code, 0.0)

    children: dict[str, list[str]] = {}
    for row in mapping.values():
        parent = (row.parent_code or "").strip()
        if parent and parent.casefold() in mapping:
            children.setdefault(mapping[parent.casefold()].code, []).append(row.code)

    def subtree(code: str, seen_codes: frozenset[str] = frozenset()) -> float:
        """Sum one entity's own tonnage with every descendant's, cycle-safely."""
        if code in seen_codes:
            return 0.0
        total_below = by_entity.get(code, 0.0)
        for child in children.get(code, ()):
            total_below += subtree(child, seen_codes | {code})
        return total_below

    hierarchy = tuple(
        EntityTotal(
            code=code,
            own_tco2e=round(by_entity.get(code, 0.0), 6),
            subtree_tco2e=round(subtree(code), 6),
        )
        for code in sorted(by_entity)
    )
    return Consolidated(
        year=year,
        total_tco2e=round(total, 6),
        by_scope={scope: round(value, 6) for scope, value in sorted(by_scope.items())},
        by_entity={code: round(value, 6) for code, value in sorted(by_entity.items())},
        sites=sites,
        unmapped_sites=tuple(sorted(unmapped)),
        unmapped_tco2e=round(sum(unmapped.values()), 6),
        duplicates=duplicates,
        duplicate_tco2e=round(sum(row.tco2e for row in duplicates), 6),
        eliminations=eliminations,
        eliminated_tco2e=eliminated,
        group_tco2e=round(total - eliminated, 6),
        hierarchy=hierarchy,
        inventory_ids=tuple(inventory_ids),
    )
