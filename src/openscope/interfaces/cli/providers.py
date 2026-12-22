"""Providers command boundary; calculation and format policies remain in their native owners."""

from __future__ import annotations

import argparse
from pathlib import Path

from openscope import __version__
from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.files.factors import write_factor_csv


def cmd_import_desnz(args: argparse.Namespace) -> int:
    """Run the existing cmd import desnz boundary with explicit native dependencies."""
    from openscope.infrastructure.files.factor_importers import desnz

    report = desnz.read_workbook(args.workbook, args.year)
    reg = FactorRegistry(report.factors)
    write_factor_csv(
        reg,
        args.out,
        header_comment=(
            f"Imported from {Path(args.workbook).name} by openscope {__version__}.\n"
            "Contains public sector information licensed under the Open Government Licence v3.0."
        ),
    )
    print(f"Wrote {len(reg)} factors to {args.out}")
    print(f"  per-gas (re-weightable to AR6): {report.per_gas}")
    print(f"  CO2e total only:                {report.total_only}")
    print(f"  energy-conversion rows skipped: {report.skipped_energy_rows}")
    print(f"  with energy content (E1-5):     {report.energy_linked}")
    print(f"  with biogenic CO2 linked:       {report.biogenic_linked}")
    print(f"  with Category 3 upstream links: {report.cat3_linked}")
    if report.skipped_unknown_unit:
        print(f"  skipped (unmapped units):       {report.skipped_unknown_unit}")
    return 0


def cmd_import_aib(args: argparse.Namespace) -> int:
    """Run the existing cmd import aib boundary with explicit native dependencies."""
    from openscope.infrastructure.files.factor_importers import aib

    report = aib.read_workbook(args.workbook, args.year)
    reg = FactorRegistry(report.factors)
    write_factor_csv(
        reg,
        args.out,
        header_comment=(
            f"Imported from {Path(args.workbook).name} by openscope {__version__}.\n"
            f"Source: Association of Issuing Bodies (AIB), European Residual Mixes, "
            f"{aib.SOURCE_URL}. Copyright AIB; cite the AIB wherever you use these values.\n"
            "g CO2/kWh converted to kg; direct CO2 from combustion only."
        ),
    )
    print(f"Wrote {len(reg)} factors to {args.out}")
    print(f"  residual mix (market-based):    {report.residual}")
    print(f"  production mix (location-based): {report.production}")
    print(f"  with generation mix (E1-5):     {report.with_mix}")
    if report.no_residual_mix:
        print(f"  no residual mix published:      {', '.join(report.no_residual_mix)}")
        print("    (use the supplier's disclosed mix for electricity bought there)")
    for problem in report.mix_not_reconciled:
        print(f"  generation mix left out:        {problem}")
    return 0


def cmd_import_eea(args: argparse.Namespace) -> int:
    """Run the existing cmd import eea boundary with explicit native dependencies."""
    from openscope.infrastructure.files.factor_importers import eea

    report = eea.read_json(args.json_file, args.first_year)
    reg = FactorRegistry(report.factors)
    write_factor_csv(
        reg,
        args.out,
        header_comment=(
            f"Imported from {Path(args.json_file).name} by openscope {__version__}.\n"
            f"Source: European Environment Agency (EEA), {eea.SOURCE_URL}\n"
            "Re-used under the EEA's reuse policy, acknowledging the EEA as the source.\n"
            "g CO2e/kWh converted to kg; generation-based grid average (location-based)."
        ),
    )
    print(f"Wrote {len(reg)} factors to {args.out}")
    print(f"  countries (incl. EU-27):  {report.countries}")
    print(f"  years:                    {report.years[0]}-{report.years[-1]}")
    print(f"  early estimate:           {report.estimated_year}")
    if report.unknown_countries:
        print(f"  skipped (unknown names):  {', '.join(report.unknown_countries)}")
    return 0


def cmd_import_useeio(args: argparse.Namespace) -> int:
    """Run the existing cmd import useeio boundary with explicit native dependencies."""
    from openscope.infrastructure.files.factor_importers import useeio

    report = useeio.import_factors(args.by_ghg, args.co2e)
    reg = FactorRegistry(report.factors)
    write_factor_csv(
        reg,
        args.out,
        header_comment=(
            f"Imported from {Path(args.by_ghg).name} by openscope {__version__}.\n"
            f"Source: {useeio.SOURCE}, {useeio.SOURCE_URL} (US public domain).\n"
            "kg of each gas per 2022 USD, purchaser price including margins."
        ),
    )
    print(f"Wrote {len(reg)} factors to {args.out}")
    print(f"  per-gas (re-weightable to AR6): {report.per_gas}")
    print(f"  published CO2e only:            {report.total_only}")
    if args.co2e is None:
        print("  (pass --co2e to reconcile per-gas totals against EPA's published CO2e)")
    return 0
