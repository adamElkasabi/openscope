"""Trusted mail worker composition; leasing/tenant audit live in native persistence."""

import smtplib
import time
from functools import partial

from openscope.identity.application.models import IdentityFailure
from openscope.infrastructure.mail import smtp
from openscope.infrastructure.persistence.sqlalchemy import outbox
from openscope.infrastructure.persistence.sqlalchemy.database import Database
from openscope.infrastructure.security.identity_effects import decrypt, mail_ready
from openscope.infrastructure.system.settings import Settings


def deliver_mail(database: Database, settings: Settings, *, maximum: int = 50) -> dict[str, int]:
    """Compose the native worker with live historical crypto/SMTP/audit seams."""
    return outbox.deliver_mail(
        database,
        ready=lambda: mail_ready(settings),
        send=lambda row: smtp.send(
            settings,
            row["recipient"],
            row["subject"],
            body=partial(decrypt, settings, row["ciphertext"]),
        ),
        clock=time,
        handled_errors=(OSError, smtplib.SMTPException, IdentityFailure),
        event=lambda conn, row, kind: outbox.supplier_mail_event(conn, row, kind),
        maximum=maximum,
    )
