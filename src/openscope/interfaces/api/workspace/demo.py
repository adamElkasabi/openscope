"""Demo feature HTTP projection and adapter composition; no business or SQL policy."""

from __future__ import annotations

from functools import partial
from pathlib import Path

from sqlalchemy.orm import Session

from openscope.infrastructure.files.activities import read_activities
from openscope.infrastructure.files.workspace_uploads import _save_upload as _save_upload
from openscope.infrastructure.persistence.sqlalchemy import workspace as workspace_repository
from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.schemas import workspace as workspace_schemas
from openscope.interfaces.api.workspace.classification import Classification
from openscope.interfaces.api.workspace.inventories import Inventories
from openscope.planning.domain.models import Scenario
from openscope.workspace.application import demo as demo_cases
from openscope.workspace.application.errors import NotFound as NotFound


class Demo:
    """Consumed demo transport boundary over native application use cases."""

    def __init__(self, settings: Settings) -> None:
        """Retain live demo configuration; file reads occur only on requested operations."""
        self.settings = settings

    def bind(self, inventories: Inventories, classification: Classification) -> None:
        """Bind creation effects after catalog construction without triggering a demo read."""
        self.inventories, self.classification = inventories, classification

    def demo_scenario(self) -> Scenario:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return demo_cases.scenario(self._demo_file, lambda path: path.read_text(encoding="utf-8"))

    def _demo_file(self, name: str) -> Path | None:
        d = self.settings.demo_dir
        if d is None or not any(n.startswith("desnz") for n in self.settings.datasets):
            return None
        p = d / name
        return p if p.is_file() else None

    def load_demo(self, session: Session) -> workspace_schemas.DemoOut:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        return workspace_schemas.DemoOut.model_validate(
            demo_cases.load(
                workspace_repository.DemoRepository(session),
                find=self._demo_file,
                create_inventory=partial(self.inventories.create_inventory, session),
                create_run=partial(self.classification.create_run, session),
                read_activities=lambda path: read_activities(path),
                read_bytes=lambda path: path.read_bytes(),
            )
        )
