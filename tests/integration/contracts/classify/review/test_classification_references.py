from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from openscope import Calculator, FactorRegistry, Inventory
from openscope.classify import (
    ClassifiedLine,
    Decision,
    LLMClassifier,
    PipelineConfig,
    RuleSet,
    Status,
    SupplierMemory,
    apply_review,
    classify_ledger,
    read_review_csv,
    to_activities,
    write_review_csv,
)
from openscope.classify.domain.models import Classification, Source
from openscope.shared.errors import OpenScopeError
from tests.support.builders.classify.FakeClient import FakeClient
from tests.support.builders.classify.line import line
from tests.support.builders.classify.lines_in import lines_in
from tests.support.builders.classify.registry import registry as registry
from tests.support.builders.classify.reply import reply
from tests.support.builders.classify.result import result
from tests.support.builders.classify.spend_factors import spend_factors as spend_factors


def test_review_roundtrip_audit_memory_and_calculation(
    tmp_path: Path, registry: FactorRegistry, spend_factors: list[Any]
) -> None:
    client = FakeClient(lambda kw: reply([result(i, confidence=0.9) for i in lines_in(kw)]))
    classified = classify_ledger(
        [
            line(
                "sw", supplier="CloudStack Inc", description="SaaS", amount=1000, date="2025-03-01"
            ),
            line("air", supplier="BlueSky Airways", description="flight", amount=2000),
            line("odd", supplier="Misc", description="services", amount=50),
            line("pay", account_name="Payroll", amount=9999),
        ],
        RuleSet.default(),
        llm=LLMClassifier(client, spend_factors),
        config=PipelineConfig(threshold=0.95),
    )
    path = tmp_path / "review.csv"
    write_review_csv(classified, path)
    rows = read_review_csv(path)
    assert [r[0].status for r in rows][:3] == [Status.NEEDS_REVIEW] * 3  # review items first

    decisions = {
        "sw": {"review_action": "accept"},
        "air": {
            "review_action": "override",
            "review_category": "6",
            "review_factor_id": "DEMO-SPEND-AIR-TRAVEL",
            "review_note": "airfare",
        },
        "odd": {"review_action": "exclude", "review_note": "pass-through cost"},
    }
    edited = [(c, decisions.get(c.line.line_id, r)) for c, r in rows]
    memory = SupplierMemory()
    outcome = apply_review(
        edited,
        "S. Daqiq",
        known_factor_ids={f.factor_id for f in registry},
        memory=memory,
        now=datetime(2025, 11, 25, tzinfo=UTC),
    )
    assert len(outcome.audit_entries) == 3
    air = next(e for e in outcome.audit_entries if e["line_id"] == "air")
    assert air["before"]["factor_id"] == "DEMO-SPEND-SOFTWARE"  # type: ignore[index]
    assert air["after"]["factor_id"] == "DEMO-SPEND-AIR-TRAVEL"  # type: ignore[index]
    assert air["reviewer"] == "S. Daqiq"
    assert memory.lookup(line("x", supplier="BlueSky Airways Ltd")) is not None

    acts = to_activities(outcome.lines)
    assert {a.activity_id for a in acts} == {"sw", "air"}
    sw = next(a for a in acts if a.activity_id == "sw")
    assert sw.price_year == 2025 and sw.unit == "USD"

    inv = Inventory(Calculator(registry).calculate_many(acts).results)
    assert inv.scope3_t() == pytest.approx((1000 * 0.08 + 2000 * 0.9) / 1000)

    mem_path = tmp_path / "mem.json"
    memory.save(mem_path)
    assert len(SupplierMemory.load(mem_path)) == 3


@pytest.mark.parametrize(
    ("review", "msg"),
    [
        ({"review_action": "override", "review_category": "6"}, "needs review_category"),
        (
            {"review_action": "override", "review_category": "6", "review_factor_id": "NOPE"},
            "unknown factor_id",
        ),
        ({"review_action": "maybe"}, "unknown review_action"),
    ],
)
def test_review_validation(review: dict[str, str], msg: str) -> None:
    c = ClassifiedLine(
        line=line("A"),
        classification=Classification(decision=Decision.UNSURE, confidence=0, source=Source.NONE),
        status=Status.NEEDS_REVIEW,
    )
    with pytest.raises(OpenScopeError, match=msg):
        apply_review([(c, review)], "me", known_factor_ids={"X"})


def test_accept_incomplete_proposal_rejected() -> None:
    c = ClassifiedLine(
        line=line("A"),
        classification=Classification(decision=Decision.UNSURE, confidence=0, source=Source.NONE),
        status=Status.NEEDS_REVIEW,
    )
    with pytest.raises(OpenScopeError, match="incomplete"):
        apply_review([(c, {"review_action": "accept"})], "me")
    with pytest.raises(OpenScopeError, match="reviewer"):
        apply_review([], " ")
