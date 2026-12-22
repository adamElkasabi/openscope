"""Existing SMTP delivery mechanics only; no database, lease, retry or audit ownership."""

import smtplib
import ssl
from collections.abc import Callable
from email.message import EmailMessage
from typing import Protocol

from openscope.identity.domain.ports import MailConfiguration


class DeliveryConfiguration(MailConfiguration, Protocol):
    """Live transport fields consumed for each send."""

    @property
    def smtp_port(self) -> int:
        """Read the current smtp port."""
        ...

    @property
    def smtp_starttls(self) -> bool:
        """Read the current smtp starttls."""
        ...

    @property
    def smtp_username(self) -> str | None:
        """Read the current smtp username."""
        ...

    @property
    def smtp_password(self) -> str | None:
        """Read the current smtp password."""
        ...


def send(
    settings: DeliveryConfiguration, recipient: str, subject: str, *, body: Callable[[], str]
) -> None:
    """Build headers before decrypting the body; preserve TLS/auth/SMTP error ordering.

    The lazy body preserves the worker's historical header validation before decrypt.
    Exceptions propagate to its existing retry boundary, including context exit errors.
    """
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = (
        settings.mail_from,
        recipient,
        subject,
    )
    message.set_content(body())
    with smtplib.SMTP(settings.smtp_host or "", settings.smtp_port, timeout=30) as smtp:
        if settings.smtp_starttls:
            smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password or "")
        smtp.send_message(message)
