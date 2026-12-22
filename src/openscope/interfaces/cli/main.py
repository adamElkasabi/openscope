"""Main command boundary; calculation and format policies remain in their native owners."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from openscope import __version__
from openscope.interfaces.cli.catalog import cmd_datasets, cmd_factors
from openscope.interfaces.cli.classification import cmd_classify, cmd_review_apply
from openscope.interfaces.cli.inventory import cmd_calculate
from openscope.interfaces.cli.planning import cmd_disclose, cmd_pathway
from openscope.interfaces.cli.providers import (
    cmd_import_aib,
    cmd_import_desnz,
    cmd_import_eea,
    cmd_import_useeio,
)
from openscope.shared.errors import OpenScopeError


def build_parser() -> argparse.ArgumentParser:
    """Run the existing build parser boundary with explicit native dependencies."""
    p = argparse.ArgumentParser(prog="openscope", description="Open-source carbon accounting")
    p.add_argument("--version", action="version", version=f"openscope {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--factors", action="append", help="Extra factor CSV (repeatable)")
    common.add_argument("--no-bundled", action="store_true", help="Ignore the sample factors")
    common.add_argument(
        "--dataset",
        action="append",
        help="Bundled dataset, e.g. desnz-2025, or desnz for every edition (repeatable)",
    )
    common.add_argument(
        "--derive-cat3",
        action="store_true",
        help="Add Scope 3 Category 3 lines (well-to-tank, T&D losses) for Scope 1/2 lines",
    )

    c = sub.add_parser("calculate", parents=[common], help="Calculate emissions from a CSV")
    c.add_argument("activities")
    c.add_argument("--gwp", default="AR6", choices=["AR5", "AR6"])
    c.add_argument("--year", type=int, help="Reporting year (for data-quality scoring)")
    c.add_argument("--fx", help="Exchange rates CSV: year,from,to,rate")
    c.add_argument("--price-index", help="Price index CSV: currency,year,index")
    c.add_argument("--out", help="Write line-level results CSV")
    c.add_argument("--json", action="store_true", help="Print JSON instead of a table")
    c.add_argument("--trace", action="store_true", help="Print the audit trail per line")
    c.set_defaults(func=cmd_calculate)

    f = sub.add_parser("factors", parents=[common], help="List available emission factors")
    f.add_argument("--search")
    f.set_defaults(func=cmd_factors)

    d = sub.add_parser("datasets", help="List bundled factor datasets")
    d.set_defaults(func=cmd_datasets)

    i = sub.add_parser("import-desnz", help="Convert a DESNZ flat-format .xlsx to factor CSV")
    i.add_argument("workbook")
    i.add_argument("--out", required=True)
    i.add_argument("--year", type=int, help="Factor year (auto-detected if omitted)")
    i.set_defaults(func=cmd_import_desnz)

    pw = sub.add_parser(
        "pathway", parents=[common], help="Simulate a decarbonisation pathway for an inventory"
    )
    pw.add_argument("activities")
    pw.add_argument("--scenario", required=True, help="Scenario JSON (see examples/)")
    pw.add_argument("--gwp", default="AR6", choices=["AR5", "AR6"])
    pw.add_argument("--json", action="store_true")
    pw.add_argument(
        "--e1-4",
        dest="e1_4",
        choices=["md", "csv", "json"],
        help="Write the ESRS E1-4 targets disclosure for the scenario in this format",
    )
    pw.add_argument("--year", type=int, help="Reporting year of the inventory (for E1-4 checks)")
    pw.add_argument("--out", help="Write the E1-4 disclosure to a file")
    pw.set_defaults(func=cmd_pathway)

    ds = sub.add_parser(
        "disclose", parents=[common], help="ESRS E1-6 / IFRS S2 GHG emissions disclosure table"
    )
    ds.add_argument("activities", help="Reporting-year activities CSV")
    ds.add_argument("--framework", default="esrs", choices=["esrs", "issb"])
    ds.add_argument("--year", type=int, help="Reporting year")
    ds.add_argument("--prior", help="Prior-year activities CSV (comparatives)")
    ds.add_argument("--base", help="Base-year activities CSV")
    ds.add_argument("--base-year", type=int)
    ds.add_argument("--net-revenue", type=float, help="Net revenue (for GHG intensity)")
    ds.add_argument("--currency", help="Currency of net revenue")
    ds.add_argument("--ets-share", type=float, help="%% of Scope 1 under regulated ETS")
    ds.add_argument(
        "--grid-mix",
        help="Mix of purchased electricity not covered by certificates, as "
        "'fossil,nuclear,renewable' %% (e.g. 40,15,45), for ESRS E1-5",
    )
    ds.add_argument("--gwp", default="AR6", choices=["AR5", "AR6"])
    ds.add_argument("--format", default="md", choices=["md", "csv", "json"])
    ds.add_argument("--out", help="Write to a file instead of stdout")
    ds.set_defaults(func=cmd_disclose)

    ee = sub.add_parser(
        "import-eea", help="Convert the EEA electricity GHG-intensity indicator to factor CSV"
    )
    ee.add_argument("json_file", help="Figure JSON from the EEA content API (see the importer)")
    ee.add_argument("--first-year", type=int, default=2015)
    ee.add_argument("--out", required=True)
    ee.set_defaults(func=cmd_import_eea)

    a = sub.add_parser("import-aib", help="Convert AIB European Residual Mixes to factor CSV")
    a.add_argument("workbook", help="AIB residual mix results workbook (.xlsx)")
    a.add_argument("--year", type=int, help="Year of the data (default: from the file name)")
    a.add_argument("--out", required=True)
    a.set_defaults(func=cmd_import_aib)

    u = sub.add_parser("import-useeio", help="Convert EPA supply chain factors to factor CSV")
    u.add_argument("by_ghg", help="SupplyChainGHGEmissionFactors_*_NAICS_byGHG_*.csv")
    u.add_argument("--co2e", help="SupplyChainGHGEmissionFactors_*_NAICS_CO2e_*.csv (reconcile)")
    u.add_argument("--out", required=True)
    u.set_defaults(func=cmd_import_useeio)

    k = sub.add_parser(
        "classify", parents=[common], help="Classify a ledger export into Scope 3 categories"
    )
    k.add_argument("ledger")
    k.add_argument("--out", required=True, help="Review CSV to write")
    k.add_argument("--rules", action="append", help="Extra rules CSV (repeatable)")
    k.add_argument("--no-default-rules", action="store_true")
    k.add_argument("--memory", help="Supplier memory JSON (read)")
    k.add_argument("--llm", action="store_true", help="Use Claude for lines rules can't decide")
    k.add_argument("--model", default="claude-opus-5-5")
    k.add_argument("--effort", default="low", choices=["low", "medium", "high", "xhigh", "max"])
    k.add_argument("--batch-size", type=int, default=25)
    k.add_argument("--threshold", type=float, default=0.85, help="Auto-accept confidence")
    k.add_argument("--currency", help="Currency when the ledger has no currency column")
    k.add_argument("--labels", help="Labelled CSV: print an evaluation report")
    k.set_defaults(func=cmd_classify)

    r = sub.add_parser(
        "review-apply", parents=[common], help="Apply reviewer decisions from a review CSV"
    )
    r.add_argument("review")
    r.add_argument("--reviewer", required=True)
    r.add_argument("--activities-out", required=True)
    r.add_argument("--audit-log", help="Append-only JSONL audit log")
    r.add_argument("--memory", help="Supplier memory JSON (read and updated)")
    r.set_defaults(func=cmd_review_apply)
    return p


def main(argv: Sequence[str] | None = None) -> int:
    """Run the existing main boundary with explicit native dependencies."""
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except OpenScopeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
