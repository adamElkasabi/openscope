"""Planning command boundary; calculation and format policies remain in their native owners."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from openscope.accounting.domain.calculator import Calculator
from openscope.accounting.domain.energy import GridMix
from openscope.accounting.domain.inventory import Inventory
from openscope.infrastructure.files.activities import read_activities
from openscope.infrastructure.serialization.json_output import dumps_json
from openscope.interfaces.cli.catalog import _registry
from openscope.shared.errors import OpenScopeError


def cmd_pathway(args: argparse.Namespace) -> int:
    """Run the existing cmd pathway boundary with explicit native dependencies."""
    import dataclasses

    from openscope.planning.domain.models import Scenario
    from openscope.planning.domain.pathways import run

    calc = Calculator(
        _registry(args.factors, args.no_bundled, args.dataset),
        args.gwp,
        None,
        derive_cat3=args.derive_cat3,
    )
    acts = read_activities(args.activities)
    batch = calc.calculate_many(acts)
    with open(args.scenario, encoding="utf-8") as fh:
        scenario = Scenario.model_validate_json(fh.read())
    descriptions = {k: a.description for k, a in batch.activities(acts).items()}
    inventory = Inventory(batch.results)
    result = run(inventory, scenario, descriptions)
    if args.e1_4:
        from openscope.infrastructure.serialization import planning_targets as target_renderers
        from openscope.planning.domain import targets

        d = targets.build(inventory, scenario, result, args.year)
        render = {
            "md": target_renderers.to_markdown,
            "csv": target_renderers.to_csv,
            "json": target_renderers.to_json,
        }
        text = render[args.e1_4](d)
        if args.out:
            Path(args.out).write_text(text, encoding="utf-8")
            print(f"Wrote ESRS E1-4 targets to {args.out}")
        else:
            print(text)
        return 0
    if args.json:
        print(dumps_json(dataclasses.asdict(result)))
        return 0
    cur = result.currency
    print(f"\n{scenario.name}  ({scenario.base_year} → {scenario.target_year})")
    print("─" * 78)
    print(f"  Base year emissions        {result.base_tco2e:>10,.1f} tCO2e")
    print(f"  {scenario.target_year} business as usual    {result.bau[-1]:>10,.1f}")
    print(
        f"  {scenario.target_year} with levers          {result.pathway[-1]:>10,.1f}"
        f"   (P10–P90 {result.p10[-1]:,.1f}–{result.p90[-1]:,.1f})"
    )
    for label, g in (("Scope 1+2", result.scope12), ("Scope 3", result.scope3)):
        status = "on track" if g.gap_tco2e <= 0 else f"short by {g.gap_tco2e:,.1f} t"
        print(
            f"  {label:<10} target {g.target_tco2e:>8,.1f}  pathway {g.pathway_tco2e:>8,.1f}"
            f"  {status:<20} P(meet) {g.probability_meets_target:.0%}"
        )
    print("\n  Marginal abatement cost curve (merit order)")
    print(f"  {'#':<3}{'Lever':<44}{'tCO2e/yr':>10}{cur + '/tCO2e':>14}")
    for lv in result.levers:
        mac = "–" if lv.mac is None else f"{lv.mac:,.0f}"
        print(f"  {lv.merit_rank:<3}{lv.name[:42]:<44}{lv.abatement_tco2e:>10,.1f}{mac:>14}")
    return 0


def _grid_mix(value: str | None) -> GridMix | None:
    """'40,15,45' -> fossil / nuclear / renewable percentages."""
    if not value:
        return None
    try:
        fossil, nuclear, renewable = (float(x) / 100 for x in value.split(","))
        return GridMix(fossil, nuclear, renewable)
    except ValueError as exc:
        raise OpenScopeError(f"--grid-mix expects 'fossil,nuclear,renewable' %: {exc}") from exc


def cmd_disclose(args: argparse.Namespace) -> int:
    """Run the existing cmd disclose boundary with explicit native dependencies."""
    from openscope.infrastructure.serialization import disclosure as renderers
    from openscope.reporting.application import build_disclosure as dc
    from openscope.reporting.domain.models import Period

    reg = _registry(args.factors, args.no_bundled, args.dataset)
    errors = 0

    def period(path: str | None, year: int | None) -> Period | None:
        """Run the existing period boundary with explicit native dependencies."""
        nonlocal errors
        if path is None:
            return None
        calc = Calculator(reg, args.gwp, year, derive_cat3=args.derive_cat3)
        batch = calc.calculate_many(read_activities(path))
        if path == args.activities:
            errors = len(batch.errors)
        return Period(Inventory(batch.results), year, args.gwp)

    current = period(args.activities, args.year)
    assert current is not None
    d = dc.build(
        current,
        framework=args.framework,
        prior=period(args.prior, args.year - 1 if args.year else None),
        base=period(args.base, args.base_year),
        net_revenue=args.net_revenue,
        revenue_currency=args.currency,
        ets_share=args.ets_share / 100 if args.ets_share is not None else None,
        calculation_errors=errors,
        grid_mix=_grid_mix(args.grid_mix),
    )
    render = {"md": renderers.to_markdown, "csv": renderers.to_csv, "json": renderers.to_json}[
        args.format
    ]
    text = render(d)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Wrote {args.framework.upper()} disclosure to {args.out}")
    else:
        print(text)
    if not d.ready:
        print("Not ready for disclosure: see the blocker checks.", file=sys.stderr)
    return 0 if d.ready else 1
