"""Read bundled synthetic PCAF templates without caching or evidence inference."""

import json
from pathlib import Path
from typing import Any


def templates() -> dict[str, Any]:
    """Synthetic examples only; never official factor or customer evidence."""
    data: dict[str, Any] = json.loads(
        (Path(__file__).parents[2] / "pcaf_templates.json").read_text()
    )
    return data
