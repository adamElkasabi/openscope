"""Run every backend test in fresh per-file processes for memory-limited development hosts.

Set OPENSCOPE_TEST_POSTGRES_OWNER for the real PostgreSQL cases. This runner does not
change assertions, skip selection or acceptance criteria; it bounds retained app registries.
"""

import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--report", default=".cache/verification/test_results.json")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
logs = root / ".cache/verification"
logs.mkdir(parents=True, exist_ok=True)
report = root / args.report
summary = {
    "status": "running",
    "mode": "fresh pytest process per file, all assertions unchanged",
    "postgres_configured": bool(os.environ.get("OPENSCOPE_TEST_POSTGRES_OWNER")),
    "tests": 0,
    "failures": 0,
    "errors": 0,
    "skipped": 0,
    "files": [],
}
report.parent.mkdir(parents=True, exist_ok=True)
for path in sorted((root / "tests").glob("test_*.py")):
    xml = logs / (path.stem + ".xml")
    log = logs / (path.stem + ".log")
    with log.open("w") as output:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", str(path), f"--junitxml={xml}"],
            cwd=root,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
    if not xml.exists():
        summary["status"] = "failed"
        report.write_text(json.dumps(summary, indent=2) + "\n")
        raise SystemExit(f"FAIL: {path.name}; see {log}")
    suites = ET.parse(xml).getroot()
    counts = {
        key: sum(int(s.get(key, 0)) for s in suites.iter("testsuite"))
        for key in ("tests", "failures", "errors", "skipped")
    }
    for key, value in counts.items():
        summary[key] += value
    summary["files"].append({"file": str(path.relative_to(root)), **counts})
    print(path.name, "PASS" if result.returncode == 0 else "FAIL", counts, flush=True)
    if result.returncode:
        summary["status"] = "failed"
        report.write_text(json.dumps(summary, indent=2) + "\n")
        print(log.read_text()[-8000:])
        raise SystemExit(result.returncode)
summary["status"] = "passed"
report.write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps({k: v for k, v in summary.items() if k != "files"}, indent=2))
