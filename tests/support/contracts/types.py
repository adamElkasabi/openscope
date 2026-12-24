"""Typed contracts for existing test fixtures; no fixtures or production policies live here.

JSON documents intentionally accept heterogeneous and invalid values: rejection tests
mutate them before submitting them to the actual Pydantic or HTTP boundary. Domain
objects, clients and database fixtures retain their concrete types.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Protocol, TypeAlias

if TYPE_CHECKING:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from openscope.infrastructure.persistence.sqlalchemy.database import Database as Database
    from openscope.infrastructure.system.settings import Settings as Settings

JsonObject: TypeAlias = dict[str, Any]
# Forward-referenced fixture aliases avoid importing the API/ORM into pure tests.
IdentitySetup: TypeAlias = "tuple[Settings, FastAPI, Database, TestClient]"
SupplierSetup: TypeAlias = (
    "tuple[Settings, FastAPI, TestClient, TestClient, TestClient, JsonObject, JsonObject]"
)
PostgresSetup: TypeAlias = "tuple[Database, Database, str]"
XbrlClients: TypeAlias = "tuple[TestClient, TestClient, list[int]]"


class ApiResponse(Protocol):
    """Read-only response surface used across supported Starlette HTTP transports."""

    @property
    def status_code(self) -> int: ...

    @property
    def text(self) -> str: ...

    @property
    def content(self) -> bytes: ...

    @property
    def headers(self) -> Mapping[str, str]: ...

    def json(self) -> Any: ...
