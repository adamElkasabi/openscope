"""Genuine pre-11c synthetic Service behavior/SQL/commit reference probes."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast
from unittest.mock import patch

from sqlalchemy import Table, event, select
from sqlalchemy.engine import Connection

from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.system.settings import Settings as Settings
from openscope.interfaces.api.schemas import classification as schemas__classification
from openscope.interfaces.api.workspace import composition as module
from tests.support.contracts.identity_contracts import outcome

FIXED = datetime(2025, 6, 1, tzinfo=UTC)
ACTIVITIES = (
    b"activity_id,scope,quantity,unit,factor_id,description\n"
    b"a,1,2,MMBtu,EPA-STAT-NATGAS,synthetic\n"
)
LEDGER = (
    b"line_id,supplier,description,amount,currency\n"
    b"a,Synthetic,synthetic goods,25,USD\nb,Other,synthetic refund,-5,USD\n"
)


def clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            k: ("<timestamp>" if k in {"created_at", "timestamp"} else clean(v))
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, str):
        return re.sub(r"/tmp/tmp[^ /:]+\.csv", "<upload.csv>", value)
    if isinstance(value, datetime):
        return "<timestamp>"
    return value


def service_probe(mode: str) -> dict[str, Any]:
    trace: list[Any] = []
    with TemporaryDirectory(prefix="service-before-", dir="/var/tmp") as folder:
        database = db__database.Database(f"sqlite:///{folder}/db.sqlite")
        settings = Settings(
            auth_enabled=False,
            datasets=[],
            public_demo=mode.startswith("prune"),
            demo_max_uploads=1,
        )
        service = module.create_workspace(settings)
        values: list[Any] = []

        def sql(
            conn: Connection, cursor: Any, statement: str, parameters: Any, context: Any, many: bool
        ) -> None:
            # Parameters include generated timestamps, tested through final state instead.
            trace.append(["sql", " ".join(statement.split())])

        event.listen(database.engine, "before_cursor_execute", sql)
        event.listen(database.engine, "commit", lambda conn: trace.append(["commit"]))
        event.listen(database.engine, "rollback", lambda conn: trace.append(["rollback"]))
        try:
            with database.sessions() as session:
                session.info["tenant_id"] = "synthetic"
                try:
                    if mode.startswith("factors"):
                        variants = [
                            (None, None, False, 3, 0),
                            ("diesel", None, False, 10, 0),
                            ("synthetic", 1, False, 10, 0),
                            (None, None, True, 2, 0),
                            ("  ", None, False, 1, 1),
                        ]
                        for args in variants:
                            values.append(service.catalog.factors(*args).model_dump(mode="json"))
                        values.append(service.catalog.meta().model_dump(mode="json"))
                    elif mode in {
                        "inventory",
                        "csv-error",
                        "lookup-missing",
                        "disclosure",
                        "pathway",
                    }:
                        if mode == "lookup-missing":
                            service.inventories.get_inventory(session, 999)
                        content = (
                            b"activity_id,quantity\na,2\n" if mode == "csv-error" else ACTIVITIES
                        )
                        row = service.inventories.create_inventory_from_csv(
                            session, content, name="Synthetic", gwp_set="AR6", reporting_year=2025
                        )
                        values.append(
                            service.inventories.inventory_out(row, detail=True).model_dump(
                                mode="json"
                            )
                        )
                        values.extend(
                            service.inventories.line_out(line).model_dump(mode="json")
                            for line in row.lines
                        )
                        if mode == "disclosure":
                            values.append(
                                service.reporting.disclosure(
                                    session, row, framework="esrs"
                                ).as_dict()
                            )
                        if mode == "pathway":
                            from openscope.planning.domain.models import Scenario

                            scenario = Scenario.model_validate(
                                {
                                    "name": "Synthetic",
                                    "base_year": 2025,
                                    "target_year": 2030,
                                    "levers": [],
                                    "seed": 42,
                                    "simulations": 10,
                                }
                            )
                            values.append(
                                service.reporting.pathway(row, scenario).model_dump(mode="json")
                            )
                    elif mode in {
                        "run",
                        "ledger-error",
                        "llm-disabled",
                        "review",
                        "review-invalid",
                        "review-missing",
                        "export-empty",
                        "review-export",
                        "run-missing",
                    }:
                        if mode == "run-missing":
                            service.classification.get_run(session, 999)
                        content = b"amount\n25\n" if mode == "ledger-error" else LEDGER
                        run = service.classification.create_run(
                            session,
                            content,
                            name="Synthetic",
                            threshold=0.85,
                            use_llm=mode == "llm-disabled",
                            currency=None,
                        )
                        values.append(
                            service.classification.run_out(session, run).model_dump(mode="json")
                        )
                        values.extend(
                            service.classification.run_line_out(line).model_dump(mode="json")
                            for line in run.lines
                        )
                        if mode.startswith("review"):
                            with patch(
                                "openscope.interfaces.api.workspace.classification.datetime"
                            ) as clock:
                                clock.now.return_value = FIXED
                                line = service.classification.review_line(
                                    session,
                                    run,
                                    "missing" if mode == "review-missing" else "a",
                                    schemas__classification.ReviewIn(
                                        reviewer="Synthetic",
                                        action="override"
                                        if mode in {"review-invalid", "review-export"}
                                        else "exclude",
                                        scope3_category=1,
                                        factor_id=(
                                            "NO-SUCH-FACTOR"
                                            if mode == "review-invalid"
                                            else "DEMO-SPEND-OFFICE-SUPPLIES"
                                            if mode == "review-export"
                                            else None
                                        ),
                                        note="synthetic",
                                    ),
                                )
                            values.append(
                                service.classification.run_line_out(line).model_dump(mode="json")
                            )
                        if mode in {"export-empty", "review-export"}:
                            values.append(
                                service.classification.export_run(
                                    session,
                                    run,
                                    schemas__classification.ExportIn(name="Synthetic export"),
                                ).model_dump(mode="json")
                            )
                    elif mode.startswith("prune"):
                        retained: list[object] = []
                        for i in range(3):
                            retained.append(
                                service.inventories.create_inventory_from_csv(
                                    session,
                                    ACTIVITIES,
                                    name=f"Synthetic {i}",
                                    gwp_set="AR6",
                                    reporting_year=2025,
                                )
                            )
                            retained.append(
                                service.classification.create_run(
                                    session,
                                    LEDGER,
                                    name=f"Synthetic {i}",
                                    threshold=0.85,
                                    use_llm=False,
                                    currency=None,
                                )
                            )
                        service.retention._prune(session)
                        if mode == "prune-name":
                            service.retention._check_name("  dEMo: reserved")
                    elif mode in {"demo", "demo-scenario"}:
                        settings.demo_dir = Path(folder)
                        settings.datasets.append("desnz-synthetic")
                        for filename in ["uk_demo_activities.csv", "uk_demo_activities_2024.csv"]:
                            (Path(folder) / filename).write_bytes(ACTIVITIES)
                        (Path(folder) / "ledger_sample.csv").write_bytes(LEDGER)
                        (Path(folder) / "pathway_demo_scenario.json").write_text(
                            '{"name":"Synthetic","base_year":2025,"target_year":2030}'
                        )
                        if mode == "demo":
                            values.append(service.demo.load_demo(session).model_dump(mode="json"))
                            values.append(service.demo.load_demo(session).model_dump(mode="json"))
                        else:
                            values.append(service.demo.demo_scenario().model_dump(mode="json"))
                    elif mode == "demo-unavailable":
                        service.demo.load_demo(session)
                    elif mode == "scenario-unavailable":
                        service.demo.demo_scenario()
                    else:
                        raise AssertionError(mode)
                except Exception as error:
                    values.append(outcome(error))
            # Inspect all rows with raw SQL, no tenant filter and no new Session effects.
            tables = {}
            with database.engine.connect() as connection:
                for table in [
                    cast(Table, db__models.Inventory.__table__),
                    cast(Table, db__models.ResultLine.__table__),
                    cast(Table, db__models.ClassificationRun.__table__),
                    cast(Table, db__models.RunLine.__table__),
                    cast(Table, db__models.SupplierMemoryRow.__table__),
                    cast(Table, db__models.AuditEntry.__table__),
                ]:
                    tables[table.name] = [
                        dict(row)
                        for row in connection.execute(
                            select(table).order_by(*table.primary_key.columns)
                        ).mappings()
                    ]
            return cast(dict[str, Any], clean({"values": values, "trace": trace, "tables": tables}))
        finally:
            database.engine.dispose()


MODES = [
    "demo",
    "demo-scenario",
    "factors",
    "inventory",
    "csv-error",
    "lookup-missing",
    "disclosure",
    "pathway",
    "run",
    "ledger-error",
    "llm-disabled",
    "review",
    "review-invalid",
    "review-missing",
    "export-empty",
    "review-export",
    "run-missing",
    "prune",
    "prune-name",
    "demo-unavailable",
    "scenario-unavailable",
]
