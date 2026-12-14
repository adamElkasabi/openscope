"""The API-local bridge keeps real transaction, rollback and uniqueness semantics."""

from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from support_identity_contracts import settings

from openscope.api import db
from openscope.api.identity_errors import identity_errors_from_security
from openscope.api.identity_store import IdentityStores
from openscope.identity.application.models import FailureKind, IdentityConflict, IdentityFailure


def test_scope_close_does_not_commit_and_rolls_back_outbox_together(tmp_path: Path) -> None:
    database = db.Database(f"sqlite:///{tmp_path / 'identity.db'}")
    try:
        stores = IdentityStores(database, settings())
        with pytest.raises(RuntimeError, match="abort"), stores.open() as store:
            store.add_workspace("tenant", "Workspace")
            store.flush()
            user = store.add_user(
                id="user",
                email="synthetic@example.test",
                password_hash="synthetic",
                tenant_id="tenant",
                role="admin",
                email_verified=True,
                is_active=True,
            )
            store.flush()
            store.queue_action(user, "verify")
            store.audit(user, "synthetic.rollback")
            store.flush()
            raise RuntimeError("abort")
        with database.sessions() as session:
            for model in [db.Workspace, db.User, db.ActionToken, db.MailOutbox, db.SecurityEvent]:
                assert session.scalar(select(func.count()).select_from(model)) == 0
    finally:
        database.engine.dispose()


def test_conflict_translation_is_scoped_and_does_not_commit(tmp_path: Path) -> None:
    database = db.Database(f"sqlite:///{tmp_path / 'identity.db'}")
    error = IntegrityError("synthetic statement", {}, RuntimeError("synthetic duplicate"))
    try:
        with IdentityStores(database, settings()).open() as store:
            with pytest.raises(IdentityConflict), store.conflicts():
                raise error
            with pytest.raises(IntegrityError) as caught:
                raise error
            assert caught.value is error
    finally:
        database.engine.dispose()


def test_member_lookup_keeps_explicit_tenant_boundary(tmp_path: Path) -> None:
    database = db.Database(f"sqlite:///{tmp_path / 'identity.db'}")
    try:
        with IdentityStores(database, settings()).open() as store:
            store.add_workspace("tenant", "Workspace")
            store.flush()
            store.add_user(
                id="user",
                email="synthetic@example.test",
                password_hash="synthetic",
                tenant_id="tenant",
                role="admin",
                email_verified=True,
                is_active=True,
            )
            store.commit()
            assert store.member("user", "other-tenant") is None
            assert store.member("user", "tenant") is not None
    finally:
        database.engine.dispose()


def test_only_known_security_http_errors_are_translated() -> None:
    from fastapi import HTTPException

    with pytest.raises(IdentityFailure) as caught, identity_errors_from_security():
        raise HTTPException(503, "Identity secret cannot be decrypted")
    assert caught.value.kind == FailureKind.UNAVAILABLE
    assert str(caught.value) == "Identity secret cannot be decrypted"
    original = HTTPException(418, "unexpected adapter failure")
    with pytest.raises(HTTPException) as uncaught, identity_errors_from_security():
        raise original
    assert uncaught.value is original
