from typing import Any

import pytest

from openscope import Scope3Category
from openscope.classify import (
    Decision,
    LLMClassifier,
    PipelineConfig,
    RuleSet,
    Status,
    SupplierMemory,
    classify_ledger,
    read_labels,
    read_ledger,
)
from openscope.classify.domain.models import Classification, Source
from openscope.interfaces.library import evaluation as evaluate__evaluation
from tests.support.builders.classify.constants import LABELS, LEDGER, RULES
from tests.support.builders.classify.FakeClient import FakeClient
from tests.support.builders.classify.line import line
from tests.support.builders.classify.lines_in import lines_in
from tests.support.builders.classify.reply import reply
from tests.support.builders.classify.result import result
from tests.support.builders.classify.spend_factors import spend_factors as spend_factors


def test_pipeline_order_rules_memory_llm(spend_factors: list[Any]) -> None:
    mem = SupplierMemory()
    from openscope.interfaces.library.memory import MemoryEntry

    mem.remember(
        "CloudStack Inc",
        MemoryEntry(
            decision=Decision.CLASSIFY,
            scope3_category=Scope3Category(1),
            factor_id="DEMO-SPEND-SOFTWARE",
            reviewer="sd",
            reviewed_at="2025-11-01T00:00:00+00:00",
        ),
    )
    client = FakeClient(lambda kw: reply([result(i, confidence=0.6) for i in lines_in(kw)]))
    llm = LLMClassifier(client, spend_factors)
    out = classify_ledger(
        [
            line("pay", account_name="Salaries and wages"),
            line("mem", supplier="CLOUDSTACK INC."),
            line("llm", description="something"),
        ],
        RuleSet.default(),
        mem,
        llm,
        PipelineConfig(threshold=0.85),
    )
    by_id = {c.line.line_id: c for c in out}
    assert by_id["pay"].classification.source == Source.RULE
    assert by_id["pay"].status == Status.EXCLUDED
    assert by_id["mem"].classification.source == Source.MEMORY
    assert by_id["mem"].status == Status.AUTO_ACCEPTED
    assert by_id["llm"].status == Status.NEEDS_REVIEW  # 0.6 < threshold
    assert lines_in(client.messages.calls[0]) == ["llm"]  # only undecided lines sent


def test_classified_without_factor_needs_review() -> None:
    c = Classification(
        decision=Decision.CLASSIFY,
        scope3_category=Scope3Category(6),
        confidence=0.99,
        source=Source.LLM,
    )
    out = classify_ledger([line("A")], llm=None)
    assert out[0].status == Status.NEEDS_REVIEW
    from openscope.classify.application.classify_ledger import status_for

    assert status_for(c, PipelineConfig()) == Status.NEEDS_REVIEW


def test_rules_only_baseline_on_sample_ledger() -> None:
    rules = RuleSet.default() + RuleSet.from_csv(RULES)
    classified = classify_ledger(read_ledger(LEDGER), rules)
    report = evaluate__evaluation.evaluate(classified, read_labels(LABELS))
    assert report.labelled == 40
    assert report.auto_precision == 1.0  # rules must never be wrong on the sample
    assert report.coverage == pytest.approx(15 / 40)


def test_evaluate_metrics_with_perfect_fake_llm(spend_factors: list[Any]) -> None:
    labels = read_labels(LABELS)
    truth = {}
    for lid, lab in labels.items():
        if lab == "exclude":
            truth[lid] = result(lid, decision="exclude", scope3_category=0, factor_id="")
        elif lab == "unsure":
            truth[lid] = result(
                lid, decision="unsure", scope3_category=0, factor_id="", confidence=0.3
            )
        else:
            cat = int(lab.removeprefix("cat"))
            fid = next(f.factor_id for f in spend_factors if f.scope3_category == cat)
            truth[lid] = result(lid, scope3_category=cat, factor_id=fid)

    client = FakeClient(lambda kw: reply([truth[i] for i in lines_in(kw)]))
    classified = classify_ledger(
        read_ledger(LEDGER), RuleSet.default(), llm=LLMClassifier(client, spend_factors)
    )
    report = evaluate__evaluation.evaluate(classified, labels)
    assert report.accuracy == 1.0
    assert report.auto_precision == 1.0
    assert report.coverage == pytest.approx(39 / 40)  # only the vague line is left for review
