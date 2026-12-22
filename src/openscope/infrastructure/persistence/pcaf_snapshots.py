"""SQLAlchemy snapshot storage on the caller's existing tenant-bound session.

Unique-key reservation, nested transactions and immutable-baseline comparisons
retain their original order. No engine/session factory or hidden transaction is added.
"""

import hashlib
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from openscope.infrastructure.persistence.sqlalchemy import models as db
from openscope.pcaf.application.ports import FrozenValuationConflict
from openscope.pcaf.schemas import v2


def check_frozen_valuations(body: v2.Portfolio, session: Session, *, reserve: bool) -> None:
    """Unique tenant/property/origination ledger serializes concurrent first snapshots.

    Nested transaction isolates a concurrent unique-key conflict without aborting the
    portfolio transaction. The losing transaction re-reads and compares the winner.
    """
    tenant = session.info.get("tenant_id", "legacy")
    for e in body.exposures:
        if not isinstance(e, v2.Included) or not isinstance(e.asset, v2.Building):
            continue
        if e.valuation is None:
            continue
        key = hashlib.sha256(
            json.dumps(
                [e.asset.country, e.asset.property_id, e.origination_date.isoformat()]
            ).encode()
        ).hexdigest()
        snapshot = {
            k: v
            for k, v in e.valuation.model_dump(mode="json").items()
            if k in {"basis", "amount", "currency", "as_of", "first_accounting_date"}
        }
        row = session.get(db.PcafValuationLock, (tenant, key))
        if row is None and reserve and (e.valuation.basis == "latest_property_value_frozen"):
            connection = session.connection()
            driver = connection.connection.driver_connection
            # Legacy sqlite3 mode does not BEGIN for SELECT. Without a real
            # outer transaction, releasing this SAVEPOINT commits the lock.
            if (
                connection.dialect.name == "sqlite"
                and driver is not None
                and not driver.in_transaction
            ):
                connection.exec_driver_sql("BEGIN")
            try:
                with session.begin_nested():
                    session.add(db.PcafValuationLock(key=key, valuation=snapshot))
                    session.flush()
            except IntegrityError:
                pass
            row = session.get(db.PcafValuationLock, (tenant, key))
            if row is None:
                raise FrozenValuationConflict("Could not reserve frozen valuation; retry")
        if row is not None and row.valuation != snapshot:
            raise FrozenValuationConflict(
                "Property fallback valuation is frozen by an earlier saved snapshot; "
                "amount, currency, valuation date and first accounting date must remain unchanged"
            )


class SqlAlchemySnapshotStore:
    """Implement the snapshot consumer contract without changing session ownership."""

    def __init__(self, session: Session) -> None:
        """Bind the existing request session, including its tenant and transaction state."""
        self.session = session

    def check_frozen_valuations(self, body: v2.Portfolio, *, reserve: bool) -> None:
        """Execute the original atomic reservation/check on the same session."""
        check_frozen_valuations(body, self.session, reserve=reserve)

    def save_snapshot(self, data: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
        """Add and commit the original snapshot row and any pending baseline reservations."""
        row = db.PortfolioRow(data=data, result=result)
        self.session.add(row)
        self.session.commit()
        return {"id": row.id, "data": row.data, "result": row.result}

    def list_snapshots(self) -> list[dict[str, Any]]:
        """Retain the tenant-filtered descending-ID query and original response shape."""
        return [
            {"id": r.id, "data": r.data, "result": r.result}
            for r in self.session.scalars(
                select(db.PortfolioRow).order_by(db.PortfolioRow.id.desc())
            )
        ]

    def get_snapshot(self, portfolio_id: int) -> dict[str, Any] | None:
        """Use the original session lookup; missing or invisible rows return None."""
        row = self.session.get(db.PortfolioRow, portfolio_id)
        if row is None:
            return None
        return {"id": row.id, "data": row.data, "result": row.result}
