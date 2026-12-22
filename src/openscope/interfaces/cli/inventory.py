"""Inventory command boundary; calculation and format policies remain in their native owners."""

from __future__ import annotations

import argparse
import sys

from openscope.accounting.domain.calculator import Calculator
from openscope.accounting.domain.inventory import Inventory
from openscope.infrastructure.files.activities import read_activities
from openscope.infrastructure.files.money import load_fx_csv, load_price_index_csv
from openscope.infrastructure.files.results import write_results
from openscope.infrastructure.serialization.json_output import dumps_json
from openscope.interfaces.cli.catalog import _registry
from openscope.shared.money import FXTable, PriceIndex, SpendNormaliser


def _print_summary(inv: Inventory) -> None:
    s = inv.summary()
    print("\nGHG inventory summary (tCO2e)")
    print("─" * 60)
    print(f"  Scope 1                                 {s['scope1_tco2e']:>14,.3f}")
    print(f"  Scope 2 (location-based)                {s['scope2_location_tco2e']:>14,.3f}")
    print(f"  Scope 2 (market-based)                  {s['scope2_market_tco2e']:>14,.3f}")
    if s["scope2_market_fallback_sites"]:
        sites = ", ".join(s["scope2_market_fallback_sites"])
        print(f"    (grid-average fallback for: {sites})")
    print(f"  Scope 3                                 {s['scope3_tco2e']:>14,.3f}")
    for cat, v in s["scope3_by_category_tco2e"].items():
        print(f"    {cat[:40]:<40}{v:>12,.3f}")
    print("─" * 60)
    print(f"  Total                                   {s['total_tco2e']:>14,.3f}")
    print(f"\n  Line items: {s['line_items']}   Weighted data quality: {s['data_quality_score']}/5")
    if s["illustrative_factor_share"] > 0:
        print(
            f"  ⚠  {s['illustrative_factor_share']:.0%} of emissions use ILLUSTRATIVE factors "
            "— not suitable for disclosure."
        )


def cmd_calculate(args: argparse.Namespace) -> int:
    """Run the existing cmd calculate boundary with explicit native dependencies."""
    normaliser = None
    if args.fx or args.price_index:
        normaliser = SpendNormaliser(
            fx=load_fx_csv(args.fx) if args.fx else FXTable(),
            prices=load_price_index_csv(args.price_index) if args.price_index else PriceIndex(),
        )
    calc = Calculator(
        _registry(args.factors, args.no_bundled, args.dataset),
        args.gwp,
        args.year,
        normaliser,
        derive_cat3=args.derive_cat3,
    )
    batch = calc.calculate_many(read_activities(args.activities))
    if batch.derived:
        print(f"Derived {len(batch.derived)} Scope 3 Category 3 lines", file=sys.stderr)
    for skipped in batch.cat3_skipped:
        print(f"  not derived (already reported): {skipped}", file=sys.stderr)
    inv = Inventory(batch.results)

    if args.out:
        write_results(batch.results, args.out)
    if args.json:
        print(
            dumps_json(
                {
                    "summary": inv.summary(),
                    "results": [r.model_dump(mode="json") for r in batch.results],
                    "errors": [e.__dict__ for e in batch.errors],
                }
            )
        )
    else:
        if args.trace:
            for r in batch.results:
                print(f"\n[{r.activity_id}]")
                for t in r.trace:
                    print(f"  {t}")
        _print_summary(inv)
        if args.out:
            print(f"\n  Results written to {args.out}")
    for e in batch.errors:
        print(f"ERROR {e.activity_id}: {e.message}", file=sys.stderr)
    return 1 if batch.errors else 0
