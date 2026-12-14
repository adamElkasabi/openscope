"""Real SQLAlchemy transaction rollback at the new snapshot application boundary."""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from openscope.api import db
from openscope.api.app import create_app
from openscope.api.settings import Settings
from openscope.infrastructure.persistence.pcaf_snapshots import SqlAlchemySnapshotStore
from openscope.pcaf.application import snapshots
from openscope.pcaf.schemas import v1, v2


def _frozen() -> v2.Portfolio:
    refs = json.loads((Path(__file__).parents[2] / "reference/pcaf_v2_cases.json").read_text())
    payload = next(r["portfolio"] for r in refs if r["id"] == "mortgages/building_energy_label")
    payload["exposures"][0]["valuation"].update(
        basis="latest_property_value_frozen",
        as_of="2023-12-31",
        first_accounting_date="2023-12-31",
        fallback_reason="Explicit frozen fallback",
    )
    return v2.Portfolio.model_validate(payload)


@pytest.mark.parametrize("stage", ["calculation", "commit"])
def test_failed_save_rolls_back_both_snapshot_and_reserved_baseline(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stage: str,
) -> None:
    app = create_app(Settings(db_url=f"sqlite:///{tmp_path}/atomic.db"))
    database = app.state.database
    try:
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            store = SqlAlchemySnapshotStore(session)
            assert store.session is session

            def fail_calculation(body: v1.Portfolio | v2.Portfolio) -> dict[str, Any]:
                assert session.scalar(select(func.count()).select_from(db.PcafValuationLock)) == 1
                raise RuntimeError("Synthetic calculation failure")

            def fail_commit(value: Session) -> None:
                if not value.in_nested_transaction():
                    raise RuntimeError("Synthetic commit failure")

            if stage == "calculation":
                monkeypatch.setattr(snapshots, "calculate_portfolio", fail_calculation)
            else:
                event.listen(session, "before_commit", fail_commit)
            with pytest.raises(RuntimeError, match=f"Synthetic {stage} failure"):
                snapshots.save_snapshot(_frozen(), store)
            if stage == "commit":
                event.remove(session, "before_commit", fail_commit)
            session.rollback()
        with database.sessions() as session:
            db.bind_tenant(session, "legacy")
            assert session.scalar(select(func.count()).select_from(db.PortfolioRow)) == 0
            assert session.scalar(select(func.count()).select_from(db.PcafValuationLock)) == 0
    finally:
        database.engine.dispose()
