from types import SimpleNamespace
from typing import Any

from tests.support.builders.classify.FakeMessages import FakeMessages


class FakeClient:
    def __init__(self, responder: Any) -> None:
        self.messages = FakeMessages(responder)
        self.beta = SimpleNamespace(messages=self.messages)
