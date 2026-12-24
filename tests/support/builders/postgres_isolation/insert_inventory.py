from __future__ import annotations

from openscope.infrastructure.persistence.sqlalchemy import database as db__database
from openscope.infrastructure.persistence.sqlalchemy import models as db__models


def insert_inventory(database: db__database.Database, tenant: str, name: str) -> int:
    with database.sessions() as s:
        s.info["tenant_id"] = tenant
        row = db__models.Inventory(
            name=name, source="upload", gwp_set="AR6", reporting_year=2025, summary={}, errors=[]
        )
        s.add(row)
        s.commit()
        return row.id
