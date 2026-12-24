from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient


def upload(client: TestClient, path: Path, **form: Any) -> Any:
    with path.open("rb") as fh:
        return client.post(
            "/api/inventories", files={"file": (path.name, fh, "text/csv")}, data=form
        )
