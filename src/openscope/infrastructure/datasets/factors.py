"""Explicit packaged-factor catalog and loading; resource names stay versioned."""

from importlib import resources

from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.files.factors import read_factor_rows
from openscope.shared.errors import FactorError

__all__ = ["available_factor_datasets", "load_bundled_factors", "load_factor_dataset"]

_BUNDLED = "sample_factors.csv"
_DATASETS = {
    "sample": _BUNDLED,
    "desnz-2024": "desnz_2024.csv",
    "desnz-2025": "desnz_2025.csv",
    "desnz-2026": "desnz_2026.csv",
    "useeio-1.3": "useeio_1_3.csv",
    "eea-electricity": "eea_electricity.csv",
}


def available_factor_datasets() -> list[str]:
    """Return a fresh sorted list of the explicitly supported bundled datasets."""
    return sorted(_DATASETS)


def load_bundled_factors() -> FactorRegistry:
    """Load the small sample dataset, retaining illustrative/reference statuses.

    Returns:
        A registry from the package's historical sample resource.

    Raises:
        OSError: If the packaged resource is missing or unreadable.
        FactorError: If packaged rows are invalid or duplicated.
    """
    return load_factor_dataset("sample")


def load_factor_dataset(name: str) -> FactorRegistry:
    """Load one packaged dataset or merge all editions of a yearless name.

    Args:
        name: Case-insensitive exact catalog name or yearless prefix, such as desnz.

    Returns:
        A registry with the original edition merge order and override behavior.

    Raises:
        FactorError: If the name is unknown or rows are invalid/duplicated.
        OSError: If a packaged resource cannot be read.
    """
    editions = sorted(n for n in _DATASETS if n.startswith(f"{name.lower()}-"))
    if name.lower() not in _DATASETS and editions:
        merged = FactorRegistry()
        for n in editions:
            merged = merged.merge(load_factor_dataset(n))
        return merged
    file = _DATASETS.get(name.lower())
    if file is None:
        raise FactorError(f"Unknown dataset '{name}'. Available: {sorted(_DATASETS)}")
    ref = resources.files("openscope.factors.data").joinpath(file)
    with ref.open("r", encoding="utf-8") as fh:
        return FactorRegistry(read_factor_rows(fh, file))
