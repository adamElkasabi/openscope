"""Own integration-test clients, SQL sessions/connections and pools until teardown.

The hooks only register existing resources. Request handling, transactions, factory
construction and security checks execute unchanged. Explicit teardown precedes
framework-cache eviction and collection, so SQLite is never left to finalizers.
"""

from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from functools import wraps
from typing import Any
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session, SessionTransaction

from tests.support.framework.resources import release_application_test_resources


@contextmanager
def managed_integration_resources() -> Iterator[None]:
    """Register resources during a test and close them even on assertion/setup failure."""
    engines: set[Engine] = set()
    connections: set[Connection] = set()
    sessions: set[Session] = set()
    clients: list[TestClient] = []
    touched = False
    original = TestClient.__init__
    original_exit = TestClient.__exit__

    @wraps(original)
    def initialize(client: TestClient, *args: Any, **kwargs: Any) -> None:
        nonlocal touched
        touched = True
        original(client, *args, **kwargs)
        clients.append(client)

    def exited(client: TestClient, *args: Any) -> None:
        try:
            original_exit(client, *args)
        finally:
            if client in clients:
                clients.remove(client)

    def connected(connection: Connection) -> None:
        nonlocal touched
        touched = True
        connections.add(connection)
        engines.add(connection.engine)

    def begun(session: Session, _transaction: SessionTransaction, connection: Connection) -> None:
        sessions.add(session)
        connected(connection)

    event.listen(Engine, "engine_connect", connected)
    event.listen(Session, "after_begin", begun)
    try:
        with (
            patch.object(TestClient, "__init__", initialize),
            patch.object(TestClient, "__exit__", exited),
        ):
            yield
    finally:
        event.remove(Session, "after_begin", begun)
        event.remove(Engine, "engine_connect", connected)
        # ExitStack attempts every close even when a previous cleanup raises.
        with ExitStack() as cleanup:
            for engine in engines:
                cleanup.callback(engine.dispose)
            for connection in connections:
                cleanup.callback(connection.close)
            for session in sessions:
                cleanup.callback(session.close)
            for client in clients:
                cleanup.callback(client.close)
        clients.clear()
        sessions.clear()
        connections.clear()
        engines.clear()
        if touched:
            release_application_test_resources()
