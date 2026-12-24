from __future__ import annotations

import json

from openscope.reporting.domain.models import Disclosure, Framework, Row
from tests.support.builders.xbrl_v2.constants import ROOT


def sample() -> Disclosure:
    data = json.loads((ROOT / "examples/xbrl_validation_fixture.json").read_text())
    data["framework"] = Framework.ESRS
    data["rows"] = [Row(**r) for r in data["rows"]]
    return Disclosure(**data)
