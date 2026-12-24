"""Run the complete backend suite in one pytest process, preserving its exit status.

Set OPENSCOPE_TEST_POSTGRES_OWNER for the real PostgreSQL/RLS/concurrency cases.
Raw logs, JUnit and the concise machine-readable summary stay in ignored storage.
"""

import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    """Run acceptance and write its summary without executing on import."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", default=".cache/verification/test_results.json")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    logs = root / ".cache/verification"
    logs.mkdir(parents=True, exist_ok=True)
    report = root / args.report
    report.parent.mkdir(parents=True, exist_ok=True)
    xml = logs / "backend.xml"
    xml.unlink(missing_ok=True)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", f"--junitxml={xml}"], cwd=root, check=False
    )
    summary: dict[str, object] = {
        "status": "failed",
        "mode": "complete single-process pytest suite",
        "postgres_configured": bool(os.environ.get("OPENSCOPE_TEST_POSTGRES_OWNER")),
        "exit_code": result.returncode,
    }
    if xml.exists():
        suites = ET.parse(xml).getroot()
        counts = {
            key: sum(int(s.get(key, 0)) for s in suites.iter("testsuite"))
            for key in ("tests", "failures", "errors", "skipped")
        }
        summary.update(counts)
        if result.returncode == 0 and counts["tests"] > 0:
            summary["status"] = "passed"
    report.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return result.returncode or (0 if summary["status"] == "passed" else 1)


if __name__ == "__main__":
    raise SystemExit(main())
