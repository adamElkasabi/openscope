"""Curated, version-allowlisted inventory-row mappings; no runtime taxonomy downloads."""

from dataclasses import asdict, dataclass
from typing import Any

TAXONOMY_ID = "esrs-set1-2024"
TAXONOMY = "https://xbrl.efrag.org/taxonomy/esrs/2023-12-22"
ENTRY_POINT = TAXONOMY + "/esrs_all.xsd"
PACKAGE_URL = "https://xbrl.efrag.org/downloads/ESRS-Set1-XBRL-Taxonomy.zip"
PACKAGE_SHA256 = "f9dab98514dbb27b53f6bf94cb1980920e6029d5d21963677954275c217850b3"
MAPPING_VERSION = "inventory-e1-v2"
UTR_URL = "https://www.xbrl.org/utr/utr.xml"
UTR_SHA256 = "0236426fa29a1c1bca4b6088f65dc75d01df7c3fa716e5c5ae3f0702d0ba9002"
CATEGORY_AXIS = "Scope3GHGEmissionsCategoryGHGProtocolAxis"
BASE_AXIS = "CurrentlyStatedBaselineMilestonesOrTargetYearsAxis"
BASE_MEMBER = "BaselineYearMember"
CURRENCIES = frozenset(
    [
        "AED",
        "AUD",
        "BRL",
        "CAD",
        "CHF",
        "CNY",
        "DKK",
        "EGP",
        "EUR",
        "GBP",
        "HKD",
        "INR",
        "JPY",
        "KRW",
        "KWD",
        "MXN",
        "NOK",
        "NZD",
        "PLN",
        "QAR",
        "SAR",
        "SEK",
        "SGD",
        "USD",
        "ZAR",
    ]
)


@dataclass(frozen=True)
class Mapping:
    """One frozen reviewed row-to-concept mapping with unit and dimension policy."""

    concept: str
    source_unit: str = "tCO2e"
    export_unit: str = "tCO2e"
    scale: str = "1"
    decimals: int = 3
    dimensions: tuple[tuple[str, str], ...] = ()
    note: str = ""


MAPPINGS: dict[str, Mapping] = {
    "scope1": Mapping("GrossScope1GreenhouseGasEmissions"),
    "scope2_location": Mapping("GrossLocationBasedScope2GreenhouseGasEmissions"),
    "scope2_market": Mapping("GrossMarketBasedScope2GreenhouseGasEmissions"),
    "scope3": Mapping("GrossScope3GreenhouseGasEmissions"),
    "total_location": Mapping("LocationBasedGreenhouseGasEmissions"),
    "total_market": Mapping("MarketBasedGreenhouseGasEmissions"),
    "scope1_ets": Mapping(
        "PercentageOfScope1GreenhouseGasEmissionsFromRegulatedEmissionTradingSchemes",
        "%",
        "pure",
        "0.01",
        6,
    ),
    "energy_fossil": Mapping("EnergyConsumptionFromFossilSources", "MWh", "MWh"),
    "energy_nuclear": Mapping("EnergyConsumptionFromNuclearSources", "MWh", "MWh"),
    "energy_renewable": Mapping("EnergyConsumptionFromRenewableSources", "MWh", "MWh"),
    "energy_renewable_fuels": Mapping("FuelConsumptionFromRenewableSources", "MWh", "MWh"),
    "energy_renewable_purchased": Mapping(
        "ConsumptionOfPurchasedOrAcquiredElectricityHeatSteamAndCoolingFromRenewableSources",
        "MWh",
        "MWh",
    ),
    "energy_self_generated": Mapping(
        "ConsumptionOfSelfgeneratedNonfuelRenewableEnergy", "MWh", "MWh"
    ),
    "energy_total": Mapping("EnergyConsumptionRelatedToOwnOperations", "MWh", "MWh"),
    "energy_renewable_share": Mapping(
        "PercentageOfRenewableSourcesInTotalEnergyConsumption", "%", "pure", "0.01", 6
    ),
    "intensity_location": Mapping(
        "GHGEmissionsIntensityLocationbasedTotalGHGEmissionsPerNetRevenue",
        "revenue_intensity",
        "tCO2e_per_currency",
        "0.000001",
        9,
    ),
    "intensity_market": Mapping(
        "GHGEmissionsIntensityMarketbasedTotalGHGEmissionsPerNetRevenue",
        "revenue_intensity",
        "tCO2e_per_currency",
        "0.000001",
        9,
    ),
}
BIOGENIC = [
    "BiogenicEmissionsOfCO2FromCombustionOrBiodegradationOfBiomassNotIncludedInScope1GHGEmissions",
    "BiogenicEmissionsOfCO2FromCombustionOrBiodegradationOfBiomassNotIncludedInScope2GHGEmissions",
    (
        "BiogenicEmissionsOfCO2FromCombustionOrBiodegradationOfBiomassThat"
        "OccurInUpstreamAndDownstreamValueChainNotIncludedInScope3GHGEmiss"
        "ions"
    ),
]
for index, concept in enumerate(BIOGENIC, 1):
    MAPPINGS[f"biogenic_scope{index}"] = Mapping(
        concept,
        "tCO2",
        note=(
            "CO2 only: GWP=1; numeric tonnes unchanged, taxonomy ghgEmissionsI"
            "temType uses UTR tCO2e"
        ),
    )
CATEGORY_MEMBERS = [
    "Category1PurchasedGoodsAndServicesMember",
    "Category2CapitalGoodsMember",
    "Category3FuelAndEnergyrelatedActivitiesMember",
    "Category4UpstreamTransportationAndDistributionMember",
    "Category5WasteGeneratedInOperationsMember",
    "Category6BusinessTravelMember",
    "Category7EmployeeCommutingMember",
    "Category8UpstreamLeasedAssetsMember",
    "Category9DownstreamTransportationAndDistributionMember",
    "Category10ProcessingOfSoldProductsMember",
    "Category11UseOfSoldProductsMember",
    "Category12EndoflifeTreatmentOfSoldProductsMember",
    "Category13DownstreamLeasedAssetsMember",
    "Category14FranchisesMember",
    "Category15InvestmentsMember",
]
for index, member in enumerate(CATEGORY_MEMBERS, 1):
    MAPPINGS[f"scope3_cat_{index}"] = Mapping(
        "GrossScope3GreenhouseGasEmissions", dimensions=((CATEGORY_AXIS, member),)
    )

UNMAPPED = {
    ("biogenic"): (
        "Combined biogenic total has no reviewed aggregate mapping; scope-"
        "specific facts are tagged."
    ),
    ("energy_fossil_fuels"): (
        "Combined fossil fuel combustion row does not supply the taxonomy's fuel-type breakdown."
    ),
    "energy_undetermined": "Unknown energy source mix is not a fossil/renewable/nuclear assertion.",
    ("energy_intensity"): (
        "High-climate-impact-sector revenue boundary is not established by the inventory."
    ),
}
LIMITATIONS = [
    (
        "Partial ESRS E1-5/E1-6 inventory tagging, not all ESRS disclosure"
        "s or a filing-compliant report."
    ),
    (
        "2024 Set 1 is explicitly selected; the September 2026 revised dra"
        "ft is unsupported. Determine legal applicability separately."
    ),
    (
        "No E1-4 targets, narrative tagging, extensions, iXBRL/ESEF packag"
        "e, formula completeness or assurance opinion."
    ),
    (
        "Missing source data is omitted, not inferred; inventory rows are "
        "not a denominator for full-taxonomy coverage."
    ),
    (
        "Built-in validation is limited to the supported subset; independe"
        "nt DTS/UTR validation is a separate recorded check."
    ),
]


def require_taxonomy(taxonomy_id: str) -> None:
    """Reject every taxonomy identifier outside the existing exact allowlist."""
    if taxonomy_id != TAXONOMY_ID:
        raise ValueError(f"Unsupported taxonomy {taxonomy_id!r}; select {TAXONOMY_ID}")


def catalog() -> dict[str, Any]:
    """Project the pinned profile, ordered mappings and explicit export limitations."""
    return {
        "supported": [
            {
                "id": TAXONOMY_ID,
                "label": "EFRAG ESRS Set 1 2024",
                "namespace": TAXONOMY,
                "entry_point": ENTRY_POINT,
            }
        ],
        "unsupported": [
            {
                "id": "esrs-revised-draft-2026",
                "reason": "Draft and changed concepts/boundaries; no validated mapping implemented",
            }
        ],
        "mapping_version": MAPPING_VERSION,
        "utr_url": UTR_URL,
        "utr_sha256": UTR_SHA256,
        "package_url": PACKAGE_URL,
        "package_sha256": PACKAGE_SHA256,
        "mappings": {k: asdict(v) for k, v in MAPPINGS.items()},
        "supported_intensity_currencies": sorted(CURRENCIES),
        "limitations": LIMITATIONS,
    }
