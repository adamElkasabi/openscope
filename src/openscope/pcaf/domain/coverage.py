"""Existing pinned methodology identity and explicit supported/unsupported coverage."""

from openscope.pcaf.domain.models import AssetClass

STANDARD_URL = "https://carbonaccountingfinancials.com/files/standard-launch-2025/PCAF-PartA-2025-V3-15012026.pdf"

STANDARD_SHA256 = "7c2b6b9725df9723e2837a42faf96cb5af8d821a7936b401d6ca58fbcc394a2c"

EDITION = "PCAF-PartA-2025-third-edition-2026-01-15"

NEW_CLASSES = {"use_of_proceeds", "securitizations_structured_products", "sub_sovereign_debt"}


def methodology_reference(asset: AssetClass) -> str:
    """Return the existing edition, chapter and pinned standard reference."""
    chapter = {
        AssetClass.LISTED: "5.1 / Table 5.1-2",
        AssetClass.BUSINESS: "5.2 / Table 5.2-1",
        AssetClass.PROJECT: "5.3 / Table 5.3-1",
        AssetClass.CRE: "5.4 / Table 5.4-1",
        AssetClass.MORTGAGE: "5.5 / Table 5.5-1",
        AssetClass.VEHICLE: "5.6 / Table 5.6-1",
        AssetClass.SOVEREIGN: "5.9 / Table 5.9-6",
    }[asset]
    return f"{EDITION}; {chapter}; {STANDARD_URL}"


def coverage_matrix() -> dict[str, str | dict[AssetClass, list[str]] | list[str]]:
    """Disclose only existing supported methods and explicit unsupported coverage."""
    corporate = [
        "reported",
        "physical_energy",
        "physical_production",
        "economic_revenue",
        "economic_assets",
        "economic_turnover",
    ]
    building = [
        "building_energy",
        "building_energy_label",
        "building_statistical_area",
        "building_average",
    ]
    return {
        "standard_edition": EDITION,
        "standard_url": STANDARD_URL,
        "standard_sha256": STANDARD_SHA256,
        "methods": {
            AssetClass.LISTED: corporate,
            AssetClass.BUSINESS: corporate,
            AssetClass.PROJECT: corporate,
            AssetClass.CRE: building,
            AssetClass.MORTGAGE: building,
            AssetClass.VEHICLE: ["vehicle_fuel", "vehicle_distance"],
            AssetClass.SOVEREIGN: ["reported"],
        },
        "unsupported_asset_classes": sorted(NEW_CLASSES),
        "unsupported": [
            "sovereign physical/economic estimation",
            "Scope 3 physical estimates",
            "Scope 3 direct asset/turnover proxies",
            "automatic proxy selection",
            "embodied/construction emissions",
            "undrawn commitments",
            "inflation adjustments/fluctuation analysis",
            "automatic inference of original frozen property baselines from legacy data",
        ],
        "legacy": "Unversioned portfolios are legacy arithmetic, not v2 evidence.",
    }
