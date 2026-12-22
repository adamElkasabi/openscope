"""Catalog command boundary; calculation and format policies remain in their native owners."""

from __future__ import annotations

import argparse

from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.datasets.factors import (
    available_factor_datasets,
    load_bundled_factors,
    load_factor_dataset,
)
from openscope.infrastructure.files.factors import load_factor_csv


def _registry(
    extra: list[str] | None, no_bundled: bool, datasets: list[str] | None = None
) -> FactorRegistry:
    reg = FactorRegistry() if no_bundled else load_bundled_factors()
    for name in datasets or []:
        reg = reg.merge(load_factor_dataset(name))
    for path in extra or []:
        reg = reg.merge(load_factor_csv(path))
    return reg


def cmd_factors(args: argparse.Namespace) -> int:
    """Run the existing cmd factors boundary with explicit native dependencies."""
    reg = _registry(args.factors, args.no_bundled, args.dataset)
    for f in reg.search(text=args.search):
        val = (
            f"{f.co2e_kg} kgCO2e"
            if f.co2e_kg is not None
            else ", ".join(f"{g}={v}" for g, v in f.gases.items())
        )
        print(f"{f.factor_id:<28} {f.status.value:<12} per {f.activity_unit:<6} {val:<32} {f.name}")
    return 0


def cmd_datasets(args: argparse.Namespace) -> int:
    """Run the existing cmd datasets boundary with explicit native dependencies."""
    for name in available_factor_datasets():
        print(f"{name:<14} {len(load_factor_dataset(name)):>6} factors")
    return 0
