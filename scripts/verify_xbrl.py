"""Audit the pinned official taxonomy and independently validate the synthetic broad instance.

No implicit downloads. Use --download-package to fetch the fixed, hash-pinned EFRAG URL.
External schema dependencies must already be in --arelle-cache; --prepare-online explicitly
allows Arelle to warm that cache, then validation is repeated offline. No customer data used.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from openscope.reporting.composition import to_xbrl
from openscope.reporting.domain.models import Disclosure, Framework, Row
from openscope.reporting.domain.xbrl_catalog import (
    BASE_AXIS,
    BASE_MEMBER,
    MAPPING_VERSION,
    MAPPINGS,
    PACKAGE_SHA256,
    PACKAGE_URL,
    TAXONOMY_ID,
    UTR_SHA256,
)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def audit(package: Path) -> dict[str, str]:
    if digest(package.read_bytes()) != PACKAGE_SHA256:
        raise ValueError("Official taxonomy package hash mismatch; review a versioned update")
    base = "ESRS-Set1-XBRL-Taxonomy/xbrl.efrag.org/taxonomy/esrs/2023-12-22/"
    with zipfile.ZipFile(package) as archive:
        names = [
            "common/esrs_cor.xsd",
            "all/linkbases/def_esrs_301050.xml",
            "all/linkbases/def_esrs_301060.xml",
        ]
        evidence = {name: archive.read(base + name) for name in names}
    schema = ET.fromstring(evidence[names[0]])
    elements = {
        e.get("name"): e for e in schema.findall("{http://www.w3.org/2001/XMLSchema}element")
    }
    for mapping in MAPPINGS.values():
        element = elements[mapping.concept]
        assert element.get("abstract") == "false"
        assert element.get("{http://www.xbrl.org/2003/instance}periodType") == "duration"
        expected = {
            "pure": "dtr-types:percentItemType",
            "MWh": "dtr-types:energyItemType",
            "tCO2e": "dtr-types:ghgEmissionsItemType",
            "tCO2e_per_currency": "dtr-types:ghgEmissionsPerMonetaryItemType",
        }
        assert element.get("type") == expected[mapping.export_unit]
        for axis, member in (*mapping.dimensions, (BASE_AXIS, BASE_MEMBER)):
            assert elements[axis].get("substitutionGroup") == "xbrldt:dimensionItem"
            assert elements[member].get("type") == "dtr-types:domainItemType"
            assert axis.encode() in evidence[names[2]] and member.encode() in evidence[names[2]]
    return {name: digest(data) for name, data in evidence.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--arelle-cache", type=Path, required=True)
    parser.add_argument(
        "--utr", type=Path, required=True, help="Operator-reviewed local XBRL UTR XML"
    )
    parser.add_argument("--download-package", action="store_true")
    parser.add_argument("--prepare-online", action="store_true")
    parser.add_argument(
        "--output", type=Path, default=Path(".cache/verification/xbrl_external_validation.json")
    )
    args = parser.parse_args()
    if args.download_package:
        args.package.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(PACKAGE_URL, timeout=60) as response:
            data = response.read(5 * 1024 * 1024)
        if digest(data) != PACKAGE_SHA256:
            raise ValueError("Downloaded package hash mismatch")
        args.package.write_bytes(data)
    source_hashes = audit(args.package)
    if digest(args.utr.read_bytes()) != UTR_SHA256:
        raise ValueError("UTR snapshot hash mismatch; review a versioned update")
    root = Path(__file__).resolve().parents[1]
    sample = json.loads((root / "examples/xbrl_validation_fixture.json").read_text())
    sample["rows"] = [Row(**r) for r in sample["rows"]]
    sample["framework"] = Framework(sample["framework"])
    xml = to_xbrl(Disclosure(**sample), "SYNTHETIC-ENTITY", "https://example.org/entities")
    workspace = root / ".cache/xbrl-validation"
    workspace.mkdir(parents=True, exist_ok=True)
    fixture = workspace / "broad.xbrl"
    fixture.write_text(xml)
    bad = workspace / "broken.xbrl"
    bad.write_text(xml.replace('unitRef="tCO2e"', 'unitRef="missing"', 1))
    executable = shutil.which("arelleCmdLine")
    if not executable:
        raise RuntimeError("Install the pinned xbrl-validation extra")
    from importlib.metadata import version

    assert version("arelle-release") == "2.48.1", "Use the recorded independent processor version"
    env = {**os.environ, "XDG_CONFIG_HOME": str(workspace / "config")}

    def run(path: Path, *, online: bool = False) -> dict[str, object]:
        log = workspace / (path.stem + ("-online" if online else "") + ".xml")
        # Arelle appends XML logs; a repeat must not parse concatenated documents.
        log.unlink(missing_ok=True)
        command = [
            executable,
            "--file",
            str(path),
            "--packages",
            str(args.package.resolve()),
            "--cacheDirectory",
            str(args.arelle_cache.resolve()),
            "--workOnline" if online else "--workOffline",
            "--validate",
            "--formula",
            "none",
            "--utr",
            "--utrUrl",
            str(args.utr.resolve()),
            "--logFile",
            str(log),
        ]
        result = subprocess.run(
            command,
            env=env,
            capture_output=True,
            timeout=180,
            check=False,
        )
        if result.returncode or not log.exists():
            raise RuntimeError("Arelle did not complete; inspect local logs")
        entries = ET.parse(log).getroot().findall("entry")
        errors = [
            e.get("code")
            for e in entries
            if e.get("level", "").lower() in {"error", "critical", "fatal"}
        ]
        warnings = [e.get("code") for e in entries if e.get("level", "").lower() == "warning"]
        completed = any("validated in" in e.findtext("message", "") for e in entries)
        return {
            "completed": completed,
            "errors": errors,
            "warnings": warnings,
            "offline": not online,
        }

    if args.prepare_online:
        run(fixture, online=True)
    good = run(fixture)
    negative = run(bad)
    passed = (
        good["completed"]
        and not good["errors"]
        and not good["warnings"]
        and negative["completed"]
        and bool(negative["errors"])
    )
    report = {
        "status": "passed" if passed else "failed",
        "processor": "Arelle",
        "version": version("arelle-release"),
        "taxonomy_id": TAXONOMY_ID,
        "mapping_version": MAPPING_VERSION,
        "package_url": PACKAGE_URL,
        "package_sha256": PACKAGE_SHA256,
        "source_sha256": source_hashes,
        "utr_sha256": digest(args.utr.read_bytes()),
        "instance_sha256": digest(xml.encode()),
        "synthetic_fixture": "examples/xbrl_validation_fixture.json",
        "mapped_rows": len(MAPPINGS),
        "fact_count": sum(
            e.tag.startswith("{https://xbrl.efrag.org/taxonomy/esrs/") for e in ET.fromstring(xml)
        ),
        "positive": good,
        "negative_broken_unit_reference": negative,
        "validation_scope": ["XML Schema/XBRL 2.1", "XBRL Dimensions", "UTR"],
        "formula_completeness": "not evaluated (--formula none)",
        "filing_compliant": False,
        ("limits"): (
            "Synthetic supported subset only, not all ESRS disclosures, iXBRL/ESEF or assurance"
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
