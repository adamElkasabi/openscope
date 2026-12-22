"""Demonstrated identity operations; no ORM, HTTP, crypto implementation or sender imports."""

from contextlib import AbstractContextManager
from typing import Any, Protocol


class User(Protocol):
    """Transaction-scoped user view; implementations retain version/lock behavior."""

    id: str
    email: str
    tenant_id: str
    role: str
    password_hash: str
    is_active: bool
    email_verified: bool
    mfa_ciphertext: str | None
    mfa_last_step: int
    recovery_hashes: list[Any]


class Login(Protocol):
    """Transaction-scoped login view; implementations retain version/lock behavior."""

    token_hash: str
    user_id: str
    expires_at: float
    mfa_authenticated: bool


class Enrollment(Protocol):
    """Transaction-scoped enrollment view; implementations retain version/lock behavior."""

    user_id: str
    ciphertext: str
    expires_at: float


class Action(Protocol):
    """Transaction-scoped action view; implementations retain version/lock behavior."""

    used_at: float | None


class Settings(Protocol):
    """Live policy configuration; do not snapshot mutable operator settings."""

    @property
    def auth_enabled(self) -> bool:
        """Return the current auth enabled setting."""
        ...

    @property
    def registration_enabled(self) -> bool:
        """Return the current registration enabled setting."""
        ...

    @property
    def require_verified_email(self) -> bool:
        """Return the current require verified email setting."""
        ...

    @property
    def require_mfa(self) -> bool:
        """Return the current require mfa setting."""
        ...

    @property
    def session_hours(self) -> int:
        """Return the current session hours setting."""
        ...


class Cookies(Protocol):
    """Cookie effects applied at the original commit/serialization point."""

    def set(self, token: str, max_age: int) -> None:
        """Set the existing secure session cookie."""
        ...

    def delete(self) -> None:
        """Delete the existing session cookie."""
        ...


class Passwords(Protocol):
    """Existing versioned password implementation, including historical verification."""

    @property
    def dummy_hash(self) -> str:
        """Return the existing fixed timing-equalization hash."""
        ...

    def hash(self, password: str) -> str:
        """Hash a password with the existing implementation."""
        ...

    def matches(self, password: str, encoded: str) -> bool:
        """Verify a current or historical encoding."""
        ...


class Security(Protocol):
    """Existing crypto/MFA operations, composed outside application code."""

    def mail_ready(self) -> None:
        """Check encryption and mail configuration in existing order."""
        ...

    def second_factor(self, user: User, code: str | None) -> bool:
        """Consume a second factor on the transaction-scoped user."""
        ...

    def encrypt(self, value: str) -> str:
        """Encrypt an identity secret."""
        ...

    def new_secret(self) -> str:
        """Generate an authenticator secret."""
        ...

    def provisioning_uri(self, secret: str, email: str) -> str:
        """Create the existing authenticator enrollment URI."""
        ...

    def throttle(self, key: str, *, limit: int) -> bool:
        """Apply the existing atomic account throttle."""
        ...


class Entropy(Protocol):
    """Generate explicit-sized identity/session/recovery randomness."""

    def token_hex(self, nbytes: int) -> str:
        """Generate the existing hexadecimal token size."""
        ...

    def token_urlsafe(self, nbytes: int) -> str:
        """Generate the existing URL-safe token size."""
        ...


class Store(Protocol):
    """One caller-scoped transaction; commit/rollback/flush points remain explicit."""

    def user(self, user_id: str) -> User | None:
        """Find a user by primary key."""
        ...

    def user_by_email(self, email: str, *, lock: bool = False) -> User | None:
        """Look up an email, optionally retaining SELECT FOR UPDATE."""
        ...

    def member(self, user_id: str, tenant_id: str) -> User | None:
        """Look up a member only within the explicit tenant."""
        ...

    def members(self, tenant_id: str) -> list[User]:
        """List users in the existing tenant query order."""
        ...

    def add_workspace(self, workspace_id: str, name: str) -> None:
        """Stage a workspace without flushing or committing."""
        ...

    def add_user(
        self,
        *,
        id: str,
        email: str,
        password_hash: str,
        tenant_id: str,
        role: str,
        email_verified: bool,
        is_active: bool,
    ) -> User:
        """Stage and return the mutable user without committing."""
        ...

    def identity(self, user: User) -> dict[str, Any]:
        """Project the existing identity including workspace lookup."""
        ...

    def bind_tenant(self, tenant_id: str) -> None:
        """Bind tenant isolation to this transaction."""
        ...

    def login(self, token_hash: str) -> Login | None:
        """Find an opaque hashed login session."""
        ...

    def add_login(
        self, token_hash: str, user_id: str, expires_at: float, mfa_authenticated: bool
    ) -> None:
        """Stage a login session."""
        ...

    def delete_login(self, login: Login) -> None:
        """Stage deletion of an existing login."""
        ...

    def logins(self, user_id: str, now: float) -> list[Login]:
        """List only the existing unexpired sessions."""
        ...

    def revoke_sessions(self, user_id: str) -> None:
        """Stage deletion of all user sessions."""
        ...

    def enrollment(self, user_id: str) -> Enrollment | None:
        """Look up a pending enrollment."""
        ...

    def add_enrollment(self, user_id: str, ciphertext: str, expires_at: float) -> None:
        """Stage a pending enrollment."""
        ...

    def delete_enrollment(self, enrollment: Enrollment) -> None:
        """Stage removal of a pending enrollment."""
        ...

    def action(self, token: str, purpose: str) -> tuple[Action, User]:
        """Resolve and lock an eligible action/user with existing diagnostics."""
        ...

    def queue_action(self, user: User, purpose: str) -> None:
        """Queue encrypted action mail in this same transaction."""
        ...

    def audit(self, user: User, event: str, **details: str | bool) -> None:
        """Stage the existing tenant-bound security event."""
        ...

    def events(self) -> list[dict[str, Any]]:
        """List existing visible events with the original order/limit."""
        ...

    def flush(self) -> None:
        """Flush without committing."""
        ...

    def commit(self) -> None:
        """Commit the current transaction, including staged security changes."""
        ...

    def rollback(self) -> None:
        """Roll back the current transaction."""
        ...

    def conflicts(self) -> AbstractContextManager[None]:
        """Translate uniqueness errors only within an explicitly handled scope."""
        ...


class Stores(Protocol):
    """Open/close transaction scopes without implicit success commits."""

    def open(self) -> AbstractContextManager[Store]:
        """Open the existing session scope; close rolls back uncommitted mutations."""
        ...
