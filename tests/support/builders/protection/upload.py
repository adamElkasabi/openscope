from fastapi.testclient import TestClient

from tests.support.builders.protection.constants import ACTS


def upload(c: TestClient, name: str, content: bytes = ACTS) -> int:
    r = c.post("/api/inventories", files={"file": ("a.csv", content, "text/csv")},
               data={"name": name, "gwp_set": "AR5"})  # fmt: skip
    return r.status_code
