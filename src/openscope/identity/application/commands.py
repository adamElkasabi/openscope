"""Immutable application inputs; HTTP DTOs keep their existing validation/schema owner."""

from dataclasses import dataclass, field


@dataclass(frozen=True, kw_only=True)
class Email:
    """Validated email values supplied by an entry point."""

    email: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class Credentials(Email):
    """Validated credentials values supplied by an entry point."""

    password: str = field(repr=False)
    totp_code: str | None = field(default=None, repr=False)


@dataclass(frozen=True, kw_only=True)
class Registration(Credentials):
    """Validated registration values supplied by an entry point."""

    workspace: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class Member(Credentials):
    """Validated member values supplied by an entry point."""

    role: str = field(default="member", repr=False)


@dataclass(frozen=True, kw_only=True)
class Invitation(Email):
    """Validated invitation values supplied by an entry point."""

    role: str = field(default="member", repr=False)


@dataclass(frozen=True, kw_only=True)
class PasswordChallenge:
    """Validated passwordchallenge values supplied by an entry point."""

    current_password: str = field(repr=False)
    totp_code: str | None = field(default=None, repr=False)


@dataclass(frozen=True, kw_only=True)
class PasswordChange(PasswordChallenge):
    """Validated passwordchange values supplied by an entry point."""

    new_password: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class Code:
    """Validated code values supplied by an entry point."""

    code: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class Token:
    """Validated token values supplied by an entry point."""

    token: str = field(repr=False)


@dataclass(frozen=True, kw_only=True)
class Reset(Token):
    """Validated reset values supplied by an entry point."""

    new_password: str = field(repr=False)
    totp_code: str | None = field(default=None, repr=False)
