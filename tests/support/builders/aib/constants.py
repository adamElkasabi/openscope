from __future__ import annotations

MIX_HEADER = (None, "RE Total", "RE wind ", "Nuclear ", "FO Total", "FO gas ", "CO2 (gCO2/kWh)")
CO2 = [
    ("Country code", "Production mix CO2", "Residual mix CO2", "Supplier mix CO2"),
    ("DE", 304.94, 701.47, 380.0),
    ("FR", 21.0, 17.11, 20.0),
    ("AT", 94.21, "NA", 69.6),
    (None, None, None, None),
]
RESIDUAL = [
    MIX_HEADER,
    ("DE", 0.016, 0.01, 0, 0.984, 0.3, 701.47),
    ("FR", "9.86%", "1%", "85.83%", "4.31%", "4%", 17.11),
    ("AT", "NA", "NA", "NA", "NA", "NA", "NA"),
]
PRODUCTION = [
    (None, "Volume [TWh]", "RE Total", "Nuclear ", "FO Total", "CO2 (gCO2/kWh)"),
    ("DE", 430.0, 0.5723, 0, 0.4277, 304.94),
    ("FR", 520.0, 0.25, 0.70, 0.045, 21.0),  # sums to 0.995: within rounding, renormalised
    ("AT", 67.2, 0.8203, 0, 0.1797, 94.21),
]
