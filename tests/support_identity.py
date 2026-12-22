"""Shared workspace-registration HTTP fixture without cross-test imports."""

from fastapi.testclient import TestClient
from support_assertions import json_object
from support_types import JsonObject


def register(client: TestClient, email: str = "one@example.com") -> JsonObject:
    r = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "long safe password 123",
            "workspace": email.split("@")[0],
        },
    )
    assert r.status_code == 201, r.text
    return json_object(r)
