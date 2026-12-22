"""Export workflow ports enforce source-first validation and original evidence ordering."""

import dataclasses
import json
from collections.abc import Mapping

import pytest

from openscope.reporting.application.xbrl import XbrlExports
from openscope.reporting.domain.models import Disclosure, Framework, Row
from openscope.reporting.domain.xbrl_catalog import TAXONOMY_ID
from openscope.reporting.domain.xbrl_facts import InstancePlan, plan_instance
from openscope.shared.validation import Check, Level


def _report() -> Disclosure:
    return Disclosure(
        Framework.ESRS,
        "Test",
        2025,
        2024,
        2020,
        [Row("scope1", "Scope 1", "Ref", "tCO2e", 1, 2, 3)],
        [],
        [],
        None,
    )


class Recorder:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.errors: list[str] = []
        self.payloads: dict[str, str] = {}
        self.fail_source = False

    def write(
        self, plan: InstancePlan, entity_identifier: str, entity_scheme: str, taxonomy_id: str
    ) -> str:
        self.events.append("write")
        assert plan.facts[0][-1] == "1.000"
        assert (entity_identifier, entity_scheme, taxonomy_id) == (
            "ID",
            "https://example.org",
            TAXONOMY_ID,
        )
        return "<instance/>"

    def validate(self, xml: str) -> list[str]:
        self.events.append("validate")
        assert xml == "<instance/>"
        return self.errors

    def source(self, report: Disclosure) -> str:
        self.events.append("source")
        if self.fail_source:
            raise TypeError("source encoding failed")
        return json.dumps(report.as_dict())

    def metadata(self, value: Mapping[str, object]) -> str:
        self.events.append("metadata")
        return json.dumps(value)

    def archive(self, payloads: Mapping[str, str]) -> bytes:
        self.events.append("archive")
        self.payloads = dict(payloads)
        return b"archive"

    def use_cases(self) -> XbrlExports:
        return XbrlExports(self.write, self.validate, self)


def test_bundle_retains_ordered_double_validation_and_all_five_members() -> None:
    recorder = Recorder()
    assert recorder.use_cases().export_bundle(_report(), "ID", "https://example.org") == b"archive"
    assert recorder.events == [
        "write",
        "validate",
        "source",
        "metadata",
        "write",
        "validate",
        "metadata",
        "metadata",
        "archive",
    ]
    assert list(recorder.payloads) == [
        "instance.xbrl",
        "source-disclosure.json",
        "coverage.json",
        "validation.json",
        "taxonomy-manifest.json",
    ]
    validation = json.loads(recorder.payloads["validation.json"])
    assert validation["valid"] and validation["filing_compliant"] is False
    assert validation["independent_processor"] == "not_run_in_request"


def test_failed_source_encoding_precedes_metadata_and_second_validation() -> None:
    recorder = Recorder()
    recorder.fail_source = True
    with pytest.raises(TypeError, match="source encoding failed"):
        recorder.use_cases().export_bundle(_report(), "ID", "https://example.org")
    assert recorder.events == ["write", "validate", "source"]


def test_adapter_validation_failure_fails_closed_and_is_recorded_without_digest() -> None:
    recorder = Recorder()
    recorder.errors = ["first", "second"]
    with pytest.raises(
        ValueError, match="Generated instance failed subset validation: first; second"
    ):
        recorder.use_cases().to_xbrl(_report(), "ID", "https://example.org")
    recorder.events.clear()
    result = recorder.use_cases().validation_report(_report(), "ID", "https://example.org")
    assert result["errors"] == ["Generated instance failed subset validation: first; second"]
    assert result["xml_sha256"] is None and result["valid"] is False
    assert recorder.events == ["write", "validate"]


@pytest.mark.parametrize("change", ["taxonomy", "blocker", "unit", "identifier", "no-facts"])
def test_invalid_sources_never_reach_adapters(change: str) -> None:
    recorder = Recorder()
    report, identifier, taxonomy = _report(), "ID", TAXONOMY_ID
    if change == "taxonomy":
        taxonomy = "unsupported"
    if change == "blocker":
        report.checks.append(Check(Level.BLOCKER, "blocked", "Blocked"))
    if change == "unit":
        report.rows[0].unit = "kg"
    if change == "identifier":
        identifier = " "
    if change == "no-facts":
        report.rows.clear()
    with pytest.raises(ValueError):
        recorder.use_cases().export_bundle(report, identifier, "https://example.org", taxonomy)
    assert recorder.events == []


def test_fact_plan_is_deeply_immutable_and_detached_from_mutable_report() -> None:
    report = _report()
    plan = plan_instance(report, "ID", "https://example.org")
    assert [c.context_id for c in plan.contexts] == ["current", "prior", "base-3"]
    assert [c.year for c in plan.contexts] == [2025, 2024, 2020]
    assert plan.units == ("tCO2e",)
    assert len(plan.facts) == 3
    report.rows[0].current = 99
    assert plan.facts[0][-1] == "1.000"
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(plan, dataclasses.fields(plan)[0].name, ())
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(plan.contexts[0], dataclasses.fields(plan.contexts[0])[0].name, "changed")
