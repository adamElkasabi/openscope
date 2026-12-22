"""Independent workflow ordering/failure tests against strict autospecced consumed ports."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, create_autospec

import pytest

from openscope.identity.application import (
    commands,
    common,
    enrollment,
    provisioning,
    recovery,
    sessions,
)
from openscope.identity.application.models import (
    FailureKind,
    IdentityConflict,
    IdentityContext,
    IdentityFailure,
)
from openscope.identity.application.ports import (
    Cookies,
    Entropy,
    Passwords,
    Security,
    Store,
    Stores,
)
from openscope.identity.domain.ports import Clock


@dataclass
class User:
    id: str = "user"
    email: str = "user@example.test"
    tenant_id: str = "tenant"
    role: str = "admin"
    password_hash: str = "encoded"
    is_active: bool = True
    email_verified: bool = True
    mfa_ciphertext: str | None = None
    mfa_last_step: int = 3
    recovery_hashes: list[Any] = field(default_factory=list)


class InjectedFailure(Exception):
    pass


class Harness:
    def __init__(self, *, fail: str | None = None) -> None:
        self.trace: list[str] = []
        self.fail = fail
        self.user = User()
        self.store: MagicMock = create_autospec(Store, instance=True, spec_set=True)
        self.stores: MagicMock = create_autospec(Stores, instance=True, spec_set=True)
        self.passwords: MagicMock = create_autospec(Passwords, instance=True, spec_set=True)
        self.security: MagicMock = create_autospec(Security, instance=True, spec_set=True)
        self.entropy: MagicMock = create_autospec(Entropy, instance=True, spec_set=True)
        self.clock: MagicMock = create_autospec(Clock, instance=True, spec_set=True)
        self.cookies: MagicMock = create_autospec(Cookies, instance=True, spec_set=True)
        self.settings = SimpleNamespace(
            auth_enabled=True,
            registration_enabled=True,
            require_verified_email=False,
            require_mfa=False,
            session_hours=12,
        )
        self.passwords.dummy_hash = "dummy"
        for name, value in {
            "user": self.user,
            "user_by_email": self.user,
            "member": self.user,
            "add_user": self.user,
            "identity": {"id": "user"},
            "enrollment": None,
            "login": None,
            "members": [],
            "logins": [],
            "events": [],
            "flush": None,
            "commit": None,
            "rollback": None,
            "add_workspace": None,
            "add_login": None,
            "delete_login": None,
            "revoke_sessions": None,
            "bind_tenant": None,
            "add_enrollment": None,
            "delete_enrollment": None,
            "queue_action": None,
            "audit": None,
        }.items():
            self.record(self.store, name, value)
        for obj, name, value in [
            (self.passwords, "matches", True),
            (self.passwords, "hash", "new-encoded"),
            (self.security, "mail_ready", None),
            (self.security, "second_factor", True),
            (self.security, "encrypt", "encrypted"),
            (self.security, "new_secret", "secret"),
            (self.security, "provisioning_uri", "uri"),
            (self.security, "throttle", True),
            (self.entropy, "token_urlsafe", "opaque-token"),
            (self.entropy, "token_hex", "hex"),
            (self.clock, "time", 1000.0),
            (self.cookies, "set", None),
            (self.cookies, "delete", None),
        ]:
            self.record(obj, name, value)
        self.stores.open.side_effect = self.open
        self.store.conflicts.side_effect = self.conflicts
        self.deps = IdentityContext(
            self.stores, self.passwords, self.security, self.entropy, self.clock, self.settings
        )

    def record(self, obj: MagicMock, name: str, value: Any) -> None:
        def call(*args: Any, **kwargs: Any) -> Any:
            self.trace.append(name)
            if self.fail == name:
                raise InjectedFailure(name)
            return value

        getattr(obj, name).side_effect = call

    @contextmanager
    def open(self) -> Iterator[Store]:
        self.trace.append("open")
        try:
            yield self.store
        finally:
            self.trace.append("close")

    @contextmanager
    def conflicts(self) -> Iterator[None]:
        self.trace.append("conflicts")
        yield


@pytest.mark.parametrize(
    "failure", [None, "token_urlsafe", "add_login", "commit", "set", "identity"]
)
def test_issue_preserves_commit_cookie_projection_order(failure: str | None) -> None:
    h = Harness(fail=failure)
    expected = ["token_urlsafe", "time", "add_login", "commit", "set", "identity"]
    if failure:
        with pytest.raises(InjectedFailure, match=failure):
            common.issue(h.deps, h.store, h.user, h.cookies)
        assert h.trace == expected[: expected.index(failure) + 1]
    else:
        assert common.issue(h.deps, h.store, h.user, h.cookies) == {
            "id": "user",
            "mfa_required": False,
        }
        assert h.trace == expected
        h.store.add_login.assert_called_once_with(
            token_hash="84d3f23da9b5f51b3269566eff05d3fb23607eeef89567f9cd280b90ca0dbc5c",
            user_id="user",
            expires_at=44200.0,
            mfa_authenticated=False,
        )


@pytest.mark.parametrize("reason", ["missing", "inactive", "unverified", "password", "factor"])
def test_login_rejections_never_audit_commit_or_set_cookie(reason: str) -> None:
    h = Harness()
    if reason == "missing":
        h.record(h.store, "user_by_email", None)
    if reason == "inactive":
        h.user.is_active = False
    if reason == "unverified":
        h.settings.require_verified_email = True
        h.user.email_verified = False
    if reason == "password":
        h.record(h.passwords, "matches", False)
    if reason == "factor":
        h.user.mfa_ciphertext = "encrypted"
        h.record(h.security, "second_factor", False)
    with pytest.raises(IdentityFailure) as caught:
        sessions.login(
            h.deps, commands.Credentials(email=h.user.email, password="password"), h.cookies, None
        )
    assert caught.value.kind == FailureKind.UNAUTHENTICATED
    assert str(caught.value) == "Invalid credentials or second factor"
    assert h.trace[:4] == ["throttle", "open", "user_by_email", "matches"]
    assert h.trace[-1] == "close"
    assert not {"audit", "commit", "set", "hash"} & set(h.trace)
    h.store.user_by_email.assert_called_once_with(h.user.email, lock=True)
    if reason == "missing":
        h.passwords.matches.assert_called_once_with("password", "dummy")


def test_login_throttle_precedes_store_and_password_work() -> None:
    h = Harness()
    h.record(h.security, "throttle", False)
    with pytest.raises(IdentityFailure) as caught:
        sessions.login(
            h.deps,
            commands.Credentials(email="user@example.test", password="password"),
            h.cookies,
            None,
        )
    assert (caught.value.kind, caught.value.retry_after) == (FailureKind.THROTTLED, 600)
    assert h.trace == ["throttle"]


def test_historical_login_upgrades_before_old_session_deletion_and_issue() -> None:
    h = Harness()
    h.user.password_hash = "scrypt$historical"
    previous = SimpleNamespace(
        token_hash="previous", user_id="other-user", expires_at=99999.0, mfa_authenticated=False
    )
    h.record(h.store, "login", previous)
    sessions.login(
        h.deps,
        commands.Credentials(email=h.user.email, password="password"),
        h.cookies,
        "old-cookie",
    )
    assert h.trace == [
        "throttle",
        "open",
        "user_by_email",
        "matches",
        "hash",
        "login",
        "delete_login",
        "audit",
        "token_urlsafe",
        "time",
        "add_login",
        "commit",
        "set",
        "identity",
        "close",
    ]
    assert h.user.password_hash == "new-encoded"
    h.store.delete_login.assert_called_once_with(previous)


@pytest.mark.parametrize(
    "principal, admin, active, role, kind",
    [
        (None, False, True, "admin", FailureKind.UNAUTHENTICATED),
        ({"id": "user"}, False, False, "admin", FailureKind.FORBIDDEN),
        ({"id": "user"}, True, True, "member", FailureKind.FORBIDDEN),
    ],
)
def test_current_denies_before_binding_tenant(
    principal: dict[str, Any] | None, admin: bool, active: bool, role: str, kind: FailureKind
) -> None:
    h = Harness()
    h.user.is_active = active
    h.user.role = role
    with pytest.raises(IdentityFailure) as caught:
        common.current(h.deps, h.store, principal, admin=admin)
    assert caught.value.kind == kind
    assert "bind_tenant" not in h.trace


@pytest.mark.parametrize("failure", ["mail_ready", "queue_action", "commit"])
def test_verified_registration_failure_does_not_issue_a_cookie(failure: str) -> None:
    h = Harness(fail=failure)
    h.settings.require_verified_email = True
    with pytest.raises(InjectedFailure, match=failure):
        provisioning.register(
            h.deps,
            commands.Registration(email="new@example.test", password="password", workspace="New"),
            h.cookies,
        )
    assert "set" not in h.trace and "add_login" not in h.trace
    if failure == "mail_ready":
        assert h.trace == ["mail_ready"]
    if failure == "commit":
        assert h.trace[-4:] == ["audit", "queue_action", "commit", "close"]


def test_registration_conflict_scope_keeps_explicit_rollback() -> None:
    h = Harness()
    h.store.flush.side_effect = [None, IdentityConflict()]
    with pytest.raises(IdentityFailure) as caught:
        provisioning.register(
            h.deps,
            commands.Registration(email="new@example.test", password="password", workspace="New"),
            h.cookies,
        )
    assert caught.value.kind == FailureKind.CONFLICT
    assert h.trace[-2:] == ["rollback", "close"]
    assert "commit" not in h.trace and "set" not in h.trace


def test_workspace_flush_is_not_inside_registration_conflict_mapping() -> None:
    h = Harness()
    h.store.flush.side_effect = IdentityConflict()
    with pytest.raises(IdentityConflict):
        provisioning.register(
            h.deps,
            commands.Registration(email="new@example.test", password="password", workspace="New"),
            h.cookies,
        )
    assert "rollback" not in h.trace and "conflicts" not in h.trace


@pytest.mark.parametrize(
    "missing, expired, enrolled", [(True, False, False), (False, True, False), (False, False, True)]
)
def test_unavailable_enrollment_does_not_consume_a_factor(
    missing: bool, expired: bool, enrolled: bool
) -> None:
    h = Harness()
    h.user.mfa_ciphertext = "already" if enrolled else None
    h.record(
        h.store,
        "enrollment",
        None
        if missing
        else SimpleNamespace(
            user_id="user", ciphertext="pending", expires_at=1000 if expired else 1001
        ),
    )
    with pytest.raises(IdentityFailure) as caught:
        enrollment.mfa_confirm(h.deps, commands.Code(code="123456"), {"id": "user"}, h.cookies)
    assert caught.value.kind == FailureKind.INVALID
    assert "second_factor" not in h.trace and "commit" not in h.trace


def test_failed_confirmation_stages_user_but_never_commits_or_issues_codes() -> None:
    h = Harness()
    h.record(
        h.store,
        "enrollment",
        SimpleNamespace(user_id="user", ciphertext="pending", expires_at=1001),
    )
    h.record(h.security, "second_factor", False)
    with pytest.raises(IdentityFailure, match="Invalid authenticator code"):
        enrollment.mfa_confirm(h.deps, commands.Code(code="123456"), {"id": "user"}, h.cookies)
    assert h.user.mfa_ciphertext == "pending" and h.user.mfa_last_step == -1
    assert h.trace[-2:] == ["second_factor", "close"]
    assert not {"token_hex", "delete_enrollment", "revoke_sessions", "commit"} & set(h.trace)


def test_confirm_revokes_and_audits_before_cookie_commit_and_returns_codes_once() -> None:
    h = Harness()
    h.record(
        h.store,
        "enrollment",
        SimpleNamespace(user_id="user", ciphertext="pending", expires_at=1001),
    )
    result = enrollment.mfa_confirm(h.deps, commands.Code(code="123456"), {"id": "user"}, h.cookies)
    assert result["recovery_codes"] == ["hex"] * 10
    assert len(h.user.recovery_hashes) == 10
    start = h.trace.index("delete_enrollment")
    assert h.trace[start:] == [
        "delete_enrollment",
        "revoke_sessions",
        "audit",
        "token_urlsafe",
        "time",
        "add_login",
        "commit",
        "set",
        "identity",
        "close",
    ]
    h.store.add_login.assert_called_once()
    assert h.store.add_login.call_args.kwargs["mfa_authenticated"] is True


def test_setup_replacement_flushes_old_enrollment_before_encrypting_new_secret() -> None:
    h = Harness()
    h.record(
        h.store, "enrollment", SimpleNamespace(user_id="user", ciphertext="old", expires_at=999)
    )
    result = enrollment.mfa_setup(
        h.deps, commands.PasswordChallenge(current_password="password"), {"id": "user"}
    )
    assert result == {"secret": "secret", "uri": "uri"}
    assert h.trace == [
        "open",
        "user",
        "bind_tenant",
        "matches",
        "new_secret",
        "enrollment",
        "delete_enrollment",
        "flush",
        "encrypt",
        "time",
        "add_enrollment",
        "audit",
        "commit",
        "provisioning_uri",
        "close",
    ]


@pytest.mark.parametrize("purpose", ["reset", "activate"])
def test_token_password_failure_does_not_consume_action_or_revoke_sessions(purpose: str) -> None:
    h = Harness()
    action = SimpleNamespace(used_at=None)
    h.record(h.store, "action", (action, h.user))
    h.user.mfa_ciphertext = "mfa"
    h.record(h.security, "second_factor", False)
    with pytest.raises(IdentityFailure, match="A valid authenticator or recovery code is required"):
        recovery.set_password_with_token(
            h.deps, commands.Reset(token="token", new_password="new"), purpose
        )
    assert action.used_at is None and h.user.password_hash == "encoded"
    assert h.trace == ["open", "action", "second_factor", "close"]


@pytest.mark.parametrize(
    "verified, purpose, eligible",
    [
        (True, "reset", True),
        (False, "reset", False),
        (True, "verify", False),
        (False, "verify", True),
    ],
)
def test_action_request_eligibility_and_enumeration_response(
    verified: bool, purpose: str, eligible: bool
) -> None:
    h = Harness()
    h.user.email_verified = verified
    call = recovery.recovery_request if purpose == "reset" else recovery.verification_request
    assert call(h.deps, commands.Email(email=h.user.email)) == {
        "status": "If the account is eligible, an email will be sent"
    }
    assert ("queue_action" in h.trace) is eligible and ("commit" in h.trace) is eligible
    assert ("audit" in h.trace) is (eligible and purpose == "reset")


@pytest.mark.parametrize("workspace, duplicate", [(" ", False), ("Workspace", True)])
def test_operator_preconditions_precede_ids_and_hashing(workspace: str, duplicate: bool) -> None:
    h = Harness()
    if not duplicate:
        h.record(h.store, "user_by_email", None)
    with pytest.raises(
        ValueError, match="Account already exists" if duplicate else "Workspace name is required"
    ):
        provisioning.provision(
            h.deps, email="user@example.test", workspace=workspace, password="password"
        )
    assert not {"token_hex", "hash", "add_workspace", "commit"} & set(h.trace)


def test_commands_do_not_include_passwords_tokens_or_email_in_repr() -> None:
    value = commands.Reset(
        token="synthetic-secret-token", new_password="synthetic-password", totp_code="123456"
    )
    assert repr(value) == "Reset()"
    assert (
        repr(commands.Credentials(email="synthetic@example.test", password="password"))
        == "Credentials()"
    )
