from __future__ import annotations

import json

from tests.support.paths import REPO_ROOT

CASE = json.loads(((REPO_ROOT / "tests") / "reference/carbon_cases.json").read_text())
