from __future__ import annotations

import json

from tests.support.builders.pcaf_v2.ReferenceCase import ReferenceCase
from tests.support.paths import REPO_ROOT

CASES: list[ReferenceCase] = json.loads(
    ((REPO_ROOT / "tests") / "reference/pcaf_v2_cases.json").read_text()
)
