"""Retention feature HTTP projection and adapter composition; no business or SQL policy."""

from __future__ import annotations

from sqlalchemy.orm import Session

from openscope.infrastructure.files.workspace_uploads import _save_upload as _save_upload
from openscope.infrastructure.persistence.sqlalchemy import workspace as workspace_repository
from openscope.infrastructure.system.settings import Settings
from openscope.workspace.application import retention as retention_cases
from openscope.workspace.application.errors import NotFound as NotFound


class Retention:
    """Consumed retention transport boundary over native application use cases."""

    def __init__(self, settings: Settings) -> None:
        """Retain live public-demo configuration without changing pruning order."""
        self.settings = settings

    def _check_name(self, name: str) -> None:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        retention_cases.check_name(name, public_demo=self.settings.public_demo)

    def _prune(self, session: Session) -> None:
        """Adapt the existing feature use case and its explicit HTTP projection."""
        retention_cases.prune(
            workspace_repository.RetentionRepository(session),
            configuration=self.settings,
        )
