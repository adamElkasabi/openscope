"""Minimal structural boundaries owned and consumed by identity policy functions.

The API currently supplies the time module, a pyotp TOTP instance and its settings.
No domain import knows those implementations. Delivery, crypto implementations and
application orchestration remain separate 9b/9c work; no unused sender/repository
abstractions are introduced here.
"""

from typing import Protocol


class Clock(Protocol):
    """Observe epoch seconds only when the existing policy requires them."""

    def time(self) -> float:
        """Return current epoch seconds."""
        ...


class TotpCodes(Protocol):
    """Supply the configured authenticator code at a specific epoch second."""

    def at(self, for_time: int) -> str:
        """Return the code for an explicit timestamp, without reading another clock."""
        ...


class MailConfiguration(Protocol):
    """Read only the three configuration values required by identity-mail policy."""

    @property
    def public_url(self) -> str | None:
        """Return the configured external application URL."""
        ...

    @property
    def smtp_host(self) -> str | None:
        """Return the configured delivery host, if any."""
        ...

    @property
    def mail_from(self) -> str | None:
        """Return the configured sender, if any."""
        ...
