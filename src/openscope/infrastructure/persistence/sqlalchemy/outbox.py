"""Native CAS outbox worker; SMTP/configuration/HTTP remain injected at composition."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

from sqlalchemy import Table, select, text, update
from sqlalchemy.engine import Connection, RowMapping

from openscope.identity.domain.ports import Clock
from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.infrastructure.persistence.sqlalchemy.database import Database


def supplier_mail_event(conn: Connection, row: RowMapping, kind: str) -> None:
    """Insert supplier audit on the same connection and transaction as delivery state."""
    if not row["supplier_tenant_id"] or row["supplier_request_id"] is None:
        return
    if conn.dialect.name == "postgresql":
        conn.execute(
            text("SELECT set_config('openscope.tenant_id', :tenant, true)"),
            {"tenant": row["supplier_tenant_id"]},
        )
    conn.execute(
        cast(Table, db.SupplierEvent.__table__)
        .insert()
        .values(
            tenant_id=row["supplier_tenant_id"],
            request_id=row["supplier_request_id"],
            kind=kind,
            actor="mail-worker",
            data={"mail_id": row["id"], "attempt": row["attempts"]},
        )
    )


def deliver_mail(
    database: Database,
    *,
    ready: Callable[[], None],
    send: Callable[[RowMapping], None],
    clock: Clock,
    handled_errors: tuple[type[Exception], ...],
    event: Callable[[Connection, RowMapping, str], None] = supplier_mail_event,
    maximum: int = 50,
) -> dict[str, int]:
    """Outbox worker; CAS leases avoid parallel delivery. SMTP may be at-least-once.

    Never logs recipient, password, secret, body or token. On success erase the body.
    Stale/expired mail is not delivered. Failures release for a later explicit retry.
    """
    ready()
    sent = failed = 0
    table = cast(Table, db.MailOutbox.__table__)
    with database.engine.begin() as conn:
        ids = list(
            conn.execute(
                select(table.c.id)
                .where(
                    table.c.delivered_at.is_(None),
                    table.c.expires_at > clock.time(),
                    table.c.claimed_until < clock.time(),
                    table.c.attempts < 5,
                )
                .order_by(table.c.id)
                .limit(maximum)
            ).scalars()
        )
    for row_id in ids:
        with database.engine.begin() as conn:
            claimed = conn.execute(
                update(table)
                .where(
                    table.c.id == row_id,
                    table.c.claimed_until < clock.time(),
                    table.c.delivered_at.is_(None),
                    table.c.expires_at > clock.time(),
                    table.c.attempts < 5,
                )
                .values(claimed_until=clock.time() + 120, attempts=table.c.attempts + 1)
            ).rowcount
            row = conn.execute(select(table).where(table.c.id == row_id)).mappings().one()
        if not claimed:
            continue
        try:
            send(row)
        except handled_errors:
            failed += 1
            with database.engine.begin() as conn:
                conn.execute(
                    update(table)
                    .where(table.c.id == row_id)
                    .values(claimed_until=clock.time() + 60)
                )
                event(conn, row, "invitation.delivery_failed")
        else:
            sent += 1
            with database.engine.begin() as conn:
                conn.execute(
                    update(table)
                    .where(table.c.id == row_id)
                    .values(delivered_at=clock.time(), ciphertext="", claimed_until=0)
                )
                event(conn, row, "invitation.delivered")
    with database.engine.begin() as conn:
        conn.execute(update(table).where(table.c.expires_at <= clock.time()).values(ciphertext=""))
    return {"sent": sent, "failed": failed}
