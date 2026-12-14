"""Frozen pre-8d rejection, bounded XML validation, CLI bytes and public signatures."""

import contextlib
import copy
import gzip
import inspect
import io
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from openscope import disclosure, xbrl
from openscope.cli import main
from openscope.infrastructure.serialization import disclosure as renderers
from openscope.reporting import composition
from openscope.reporting.application.build_disclosure import build
from openscope.reporting.domain.models import Disclosure, Framework, Row
from openscope.shared.validation import Check, Level

_BASELINE: dict[str, Any] = json.loads(
    gzip.decompress(
        (
            Path(__file__).parent
            / "fixtures/disclosure-export"
            / f"before-{sys.version_info.major}.{sys.version_info.minor}.json.gz"
        ).read_bytes()
    )
)


def _report(change: dict[str, Any]) -> Disclosure:
    data = copy.deepcopy(_BASELINE["sample"])
    data["framework"] = Framework(data["framework"])
    data["rows"] = [Row(**v) for v in data["rows"]]
    report = Disclosure(**data)
    if "field" in change:
        setattr(report, change["field"], change["value"])
    if change.get("blocker"):
        report.checks.append(Check(Level.BLOCKER, "test", "Blocked"))
    if "row" in change:
        key, field, value = change["row"]
        setattr(
            next(row for row in report.rows if row.key == key),
            field,
            float(value) if value in ["nan", "inf", "-inf"] else value,
        )
    if change.get("duplicate"):
        report.rows.append(copy.deepcopy(report.rows[0]))
    if change.get("sparse"):
        report.rows = report.rows[:1]
    return report


@pytest.mark.parametrize("case", _BASELINE["errors"], ids=lambda c: str(c["name"]))
def test_original_exact_export_errors_and_validation_envelope(case: dict[str, Any]) -> None:
    change = case["input"]
    report = _report(change)
    identifier, scheme = change.get("identifier", "ID"), change.get("scheme", "https://example.org")
    for name, expected in case["errors"].items():
        with pytest.raises(ValueError) as error:
            getattr(composition, name)(report, identifier, scheme)
        assert type(error.value).__name__ == expected["type"]
        assert str(error.value) == expected["message"]
    assert composition.validation_report(report, identifier, scheme) == case["validation"]


@pytest.mark.parametrize("case", _BASELINE["validators"], ids=lambda c: str(c["name"]))
def test_original_bounded_xml_validator_diagnostics(case: dict[str, Any]) -> None:
    assert xbrl.validate_instance(case["xml"]) == case["expected"]


@pytest.mark.parametrize(
    "case", _BASELINE["cli"], ids=lambda c: str(c["args"][-1]) + "/" + str(c["args"][-3])
)
def test_original_complete_cli_outputs(
    case: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(Path(__file__).resolve().parents[3])
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(case["args"])
    assert (code, out.getvalue(), err.getvalue()) == (case["code"], case["stdout"], case["stderr"])


def test_original_public_signatures_and_exact_canonical_aliases() -> None:
    for name, expected in _BASELINE["signatures"].items():
        module, attribute = name.split(".")
        assert (
            str(
                inspect.signature(
                    getattr({"disclosure": disclosure, "xbrl": xbrl}[module], attribute)
                )
            )
            == expected
        )
    assert disclosure.build is build
    for name in ["to_csv", "to_markdown", "to_json"]:
        assert getattr(disclosure, name) is getattr(renderers, name)
    for name in [
        "to_xbrl",
        "validation_report",
        "export_bundle",
        "tagging_report",
        "validate_instance",
    ]:
        assert getattr(xbrl, name) is getattr(composition, name)
