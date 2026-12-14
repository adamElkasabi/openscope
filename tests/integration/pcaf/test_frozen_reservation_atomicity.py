"""A released SQLite savepoint must not commit a failed PCAF reservation."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from fastapi import HTTPException
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.extensions import check_frozen_valuations
from openscope.pcaf.dispatch import calculate
from openscope.pcaf.schemas import v2


def frozen(amount: float = 1000) -> v2.Portfolio:
    refs = json.loads((Path(__file__).parents[2] / "reference/pcaf_v2_cases.json").read_text())
    payload = next(r["portfolio"] for r in refs if r["id"] == "mortgages/building_energy_label")
    payload["exposures"][0]["valuation"].update(
        basis="latest_property_value_frozen",
        amount=amount,
        as_of="2023-12-31",
        first_accounting_date="2023-12-31",
        fallback_reason="Explicit frozen fallback",
    )
    return v2.Portfolio.model_validate(payload)


@pytest.mark.parametrize("failure", ["calculation", "commit", "close"])
def test_failed_or_closed_session_rolls_back_its_reserved_baseline(
    tmp_path: Path,
    failure: str,
) -> None:
    database = db.Database(f"sqlite:///{tmp_path}/rollback.db")
    try:
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            body = frozen()
            check_frozen_valuations(body, session, reserve=True)
            assert session.scalar(select(func.count()).select_from(db.PcafValuationLock)) == 1
            if failure == "calculation":
                session.rollback()
            elif failure == "commit":
                session.add(
                    db.PortfolioRow(data=body.model_dump(mode="json"), result=calculate(body))
                )

                def fail_commit(value: Session) -> None:
                    raise RuntimeError("Synthetic outer commit failure")

                event.listen(session, "before_commit", fail_commit)
                with pytest.raises(RuntimeError, match="Synthetic outer commit failure"):
                    session.commit()
                event.remove(session, "before_commit", fail_commit)
                session.rollback()
            # The close case relies on the original context manager's rollback.
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            assert session.scalar(select(func.count()).select_from(db.PortfolioRow)) == 0
            assert session.scalar(select(func.count()).select_from(db.PcafValuationLock)) == 0
    finally:
        database.engine.dispose()


def test_read_only_check_does_not_reserve_and_successful_save_remains_frozen(
    tmp_path: Path,
) -> None:
    database = db.Database(f"sqlite:///{tmp_path}/success.db")
    try:
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            check_frozen_valuations(frozen(), session, reserve=False)
            assert session.scalar(select(func.count()).select_from(db.PcafValuationLock)) == 0
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            body = frozen()
            check_frozen_valuations(body, session, reserve=True)
            session.add(db.PortfolioRow(data=body.model_dump(mode="json"), result=calculate(body)))
            session.commit()
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            with pytest.raises(HTTPException) as caught:
                check_frozen_valuations(frozen(1100), session, reserve=False)
            assert caught.value.status_code == 409
            assert session.scalar(select(func.count()).select_from(db.PortfolioRow)) == 1
            assert session.scalar(select(func.count()).select_from(db.PcafValuationLock)) == 1
    finally:
        database.engine.dispose()


def test_sqlite_competing_first_reservations_keep_one_atomic_winner(tmp_path: Path) -> None:
    database = db.Database(f"sqlite:///{tmp_path}/race.db")
    barrier = Barrier(2)
    try:

        def save(amount: int) -> int:
            with database.sessions() as session:
                db.bind_tenant(session, "legacy")
                body = frozen(amount)
                barrier.wait(timeout=10)
                try:
                    check_frozen_valuations(body, session, reserve=True)
                    session.add(
                        db.PortfolioRow(data=body.model_dump(mode="json"), result=calculate(body))
                    )
                    session.commit()
                    return 201
                except HTTPException as exc:
                    session.rollback()
                    return exc.status_code

        with ThreadPoolExecutor(2) as workers:
            assert sorted(workers.map(save, [1100, 1200])) == [201, 409]
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            assert session.scalar(select(func.count()).select_from(db.PortfolioRow)) == 1
            assert session.scalar(select(func.count()).select_from(db.PcafValuationLock)) == 1
    finally:
        database.engine.dispose()
