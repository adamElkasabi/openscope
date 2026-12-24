from types import SimpleNamespace
from typing import Any

import pytest

from openscope import FactorRegistry, Scope3Category
from openscope.classify import (
    Decision,
    LLMClassifier,
)
from tests.support.builders.classify.FakeClient import FakeClient
from tests.support.builders.classify.line import line
from tests.support.builders.classify.lines_in import lines_in
from tests.support.builders.classify.reply import reply
from tests.support.builders.classify.result import result
from tests.support.builders.classify.spend_factors import spend_factors as spend_factors


def test_llm_request_shape(spend_factors: list[Any]) -> None:
    client = FakeClient(lambda kw: reply([result(i) for i in lines_in(kw)]))
    clf = LLMClassifier(client, spend_factors, batch_size=10)
    out = clf.classify([line("A", description="CRM subscription")])
    assert out["A"].factor_id == "DEMO-SPEND-SOFTWARE"
    assert out["A"].scope3_category == Scope3Category.PURCHASED_GOODS_AND_SERVICES

    (kw,) = client.messages.calls
    assert kw["model"] == "claude-opus-5-5"
    assert kw["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert kw["output_config"]["effort"] == "low"
    schema = kw["output_config"]["format"]["schema"]
    item = schema["properties"]["results"]["items"]
    assert set(item["properties"]["factor_id"]["enum"]) == {
        "",
        *(f.factor_id for f in spend_factors),
    }
    assert kw["fallbacks"] == "default" and kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert "untrusted data" in kw["system"][0]["text"]


def test_llm_system_prompt_is_stable_across_batches(spend_factors: list[Any]) -> None:
    client = FakeClient(lambda kw: reply([result(i) for i in lines_in(kw)]))
    clf = LLMClassifier(client, spend_factors, batch_size=2)
    clf.classify([line(str(i)) for i in range(5)])
    assert len(client.messages.calls) == 3  # 2 + 2 + 1
    systems = {c["system"][0]["text"] for c in client.messages.calls}
    assert len(systems) == 1  # identical prefix -> cacheable
    assert clf.usage.requests == 3 and clf.usage.cache_read_input_tokens == 2700


def test_llm_output_is_sanitised(spend_factors: list[Any]) -> None:
    def responder(kw: dict[str, Any]) -> Any:
        return reply(
            [
                result("A", factor_id="NOT-A-FACTOR"),  # unknown factor -> dropped
                result("B", decision="exclude", scope3_category=4, factor_id="DEMO-SPEND-FREIGHT"),
                result("C", scope3_category=0),  # classify without category -> unsure
                result("D", confidence=7),  # out-of-range confidence -> clamped
                result("ZZZ"),  # not in batch -> ignored
            ]
        )

    clf = LLMClassifier(FakeClient(responder), spend_factors)
    out = clf.classify([line("A"), line("B"), line("C"), line("D")])
    assert out["A"].factor_id is None
    assert out["B"].decision == Decision.EXCLUDE and out["B"].scope3_category is None
    assert out["C"].decision == Decision.UNSURE
    assert out["D"].confidence == 1.0
    assert "ZZZ" not in out


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_llm_failed_batch_goes_to_review(spend_factors: list[Any], stop: str) -> None:
    clf = LLMClassifier(FakeClient(lambda kw: reply([], stop_reason=stop)), spend_factors)
    assert clf.classify([line("A")]) == {}
    assert stop in clf.usage.failed_batches[0]


def test_llm_unparseable_response(spend_factors: list[Any]) -> None:
    bad = SimpleNamespace(
        stop_reason="end_turn", content=[SimpleNamespace(type="text", text="not json")], usage=None
    )
    clf = LLMClassifier(FakeClient(lambda kw: bad), spend_factors)
    assert clf.classify([line("A")]) == {}
    assert "unparseable" in clf.usage.failed_batches[0]


def test_large_catalogue_uses_string_schema_and_still_rejects_unknown_ids() -> None:
    useeio = [f for f in FactorRegistry.dataset("useeio-1.3")]
    client = FakeClient(
        lambda kw: reply(
            [
                result("A", factor_id="USEEIO-1.3-721110", scope3_category=6),
                result("B", factor_id="USEEIO-1.3-999999"),
            ]
        )
    )
    clf = LLMClassifier(client, useeio)
    out = clf.classify([line("A"), line("B")])
    schema = client.messages.calls[0]["output_config"]["format"]["schema"]
    fid = schema["properties"]["results"]["items"]["properties"]["factor_id"]
    assert "enum" not in fid
    assert out["A"].factor_id == "USEEIO-1.3-721110"
    assert out["B"].factor_id is None  # made-up id dropped
