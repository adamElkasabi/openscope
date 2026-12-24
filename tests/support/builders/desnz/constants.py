HEADER = (
    "ID",
    "Scope",
    "Level 1",
    "Level 2",
    "Level 3",
    "Level 4",
    "Column Text",
    "UOM",
    "GHG/Unit",
    "GHG Conversion Factor 2025",
)
PREAMBLE = [
    ("UK Government GHG Conversion Factors for Company Reporting",) + (None,) * 9,
    (None,) * 10,
]
ELEC = [
    ("7_400_4000_5_1", "Scope 2", "UK electricity", "Electricity generated", "Electricity: UK",
     "kWh", None, "kWh", "kg CO2e", 0.177),
    ("7_400_4000_5_2", "Scope 2", "UK electricity", "Electricity generated", "Electricity: UK",
     "kWh", None, "kWh", "kg CO2e of CO2 per unit", 0.17489),
    ("7_400_4000_5_3", "Scope 2", "UK electricity", "Electricity generated", "Electricity: UK",
     "kWh", None, "kWh", "kg CO2e of CH4 per unit", 0.0009),
    ("7_400_4000_5_4", "Scope 2", "UK electricity", "Electricity generated", "Electricity: UK",
     "kWh", None, "kWh", "kg CO2e of N2O per unit", 0.00122),
]  # fmt: skip
