"""Reproduce the factor integrity/provenance inventory, without calling the network.

python scripts/audit_factors.py --check
python scripts/audit_factors.py --write  # explicit review required for changed datasets
"""

import argparse
import hashlib
import json
from pathlib import Path

from openscope.infrastructure.files.factors import load_factor_csv

root = Path(__file__).resolve().parents[1]
manifest = root / "docs/audit/factor_manifest.json"
parser = argparse.ArgumentParser(description=__doc__)
choice = parser.add_mutually_exclusive_group(required=True)
choice.add_argument("--check", action="store_true")
choice.add_argument("--write", action="store_true")
args = parser.parse_args()
rows = []
for path in sorted((root / "src/openscope/factors/data").glob("*.csv")):
    factors = list(load_factor_csv(path))
    rows.append(
        {
            "file": str(path.relative_to(root)),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "rows": len(factors),
            "missing_source": sum(not f.source.strip() for f in factors),
            "missing_source_url": sum(not f.source_url for f in factors),
            "reference": sum(f.status.value == "reference" for f in factors),
            "illustrative": sum(f.status.value == "illustrative" for f in factors),
            "interpretation": (
                "Integrity/provenance inventory, NOT independent verification "
                "of source "
                "publications or licensing."
            ),
        }
    )
if args.write:
    manifest.write_text(json.dumps(rows, indent=2) + "\n")
elif json.loads(manifest.read_text()) != rows:
    raise SystemExit("FAIL: factor data/provenance changed; review before updating manifest")
print(f"PASS: {len(rows)} dataset manifests; {sum(r['rows'] for r in rows)} factors inventoried")
