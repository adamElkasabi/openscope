"""Rule CSV adapter, preserving regex, precedence, row numbers and errors.

Comment filtering and line numbers retain the historical parser behavior: CSV
records are counted after comment filtering, not by original physical file lines.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from openscope.classify.domain.models import Decision
from openscope.classify.domain.rules import Rule, RuleSet
from openscope.shared.errors import OpenScopeError
from openscope.shared.reporting import Scope3Category

__all__ = ["read_rule_rows", "load_rule_csv"]

_FIELDS = ("description", "supplier", "account", "account_name", "any")


def read_rule_rows(lines: list[str], origin: str) -> list[Rule]:
    """Parse rule CSV lines into ordered compiled rules without reading files.

    Args:
        lines: CSV text lines; comment lines are filtered as historically.
        origin: Source label included verbatim in existing row errors.

    Returns:
        Ordered rules with existing decision/category validation and regex flags.

    Raises:
        OpenScopeError: A field, decision, category or regex is invalid.
    """
    reader = csv.DictReader(ln for ln in lines if not ln.lstrip().startswith("#"))
    rules: list[Rule] = []
    for n, row in enumerate(reader, start=2):
        try:
            field = row["field"].strip()
            if field not in _FIELDS:
                raise ValueError(f"field must be one of {_FIELDS}")
            decision = Decision(row["decision"].strip())
            if decision == Decision.UNSURE:
                raise ValueError("rules must be 'exclude' or 'classify'")
            cat = (row.get("scope3_category") or "").strip()
            if decision == Decision.CLASSIFY and not cat:
                raise ValueError("classify rules need a scope3_category")
            rules.append(
                Rule(
                    rule_id=row["rule_id"].strip(),
                    field=field,
                    pattern=re.compile(row["pattern"], re.IGNORECASE),
                    decision=decision,
                    scope3_category=Scope3Category(int(cat)) if cat else None,
                    factor_id=(row.get("factor_id") or "").strip() or None,
                    note=(row.get("note") or "").strip(),
                )
            )
        except (KeyError, ValueError, re.error) as exc:
            raise OpenScopeError(f"{origin}:{n}: invalid rule: {exc}") from exc
    return rules


def load_rule_csv(path: str | Path) -> RuleSet:
    """Load UTF-8 CSV rules into the canonical in-memory set.

    Args:
        path: Rule CSV source path used in parse-error origins.

    Returns:
        An ordered canonical rule set, not a second matching implementation.

    Raises:
        OSError: The file cannot be read.
        OpenScopeError: A parsed row is invalid.
    """
    with Path(path).open(newline="", encoding="utf-8") as fh:
        return RuleSet(read_rule_rows(fh.read().splitlines(), str(path)))
