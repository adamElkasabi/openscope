"""Consumer contract works with a plain typed fake, without provider dependencies."""

from collections.abc import Sequence

from openscope.classify.application.classify_ledger import classify_ledger, summarise
from openscope.classify.application.ports import Classifier
from openscope.classify.domain.models import Classification, LedgerLine


def test_structural_classifier_and_independent_review_spend_expectation() -> None:
    class Fake:
        def classify(self, lines: Sequence[LedgerLine]) -> dict[str, Classification]:
            assert [row.line_id for row in lines] == ["A", "B"]
            return {"A": Classification(decision="exclude", confidence=0.9, source="llm")}

    classifier: Classifier = Fake()
    lines = [
        LedgerLine(line_id="A", amount=-75, currency="USD"),
        LedgerLine(line_id="B", amount=25, currency="USD"),
    ]
    output = classify_ledger(lines, llm=classifier)
    assert [row.status.value for row in output] == ["excluded", "needs_review"]
    assert summarise(output)["spend_share_needing_review"] == 0.25
    assert output[0].line is lines[0]
