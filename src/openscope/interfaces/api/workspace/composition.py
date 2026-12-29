"""Build the feature adapter graph once per app, never a replacement Service monolith."""

from dataclasses import dataclass

from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.workspace.assurance import Assurance
from openscope.interfaces.api.workspace.catalog import Catalog
from openscope.interfaces.api.workspace.classification import Classification
from openscope.interfaces.api.workspace.consolidation import Consolidation
from openscope.interfaces.api.workspace.demo import Demo
from openscope.interfaces.api.workspace.inventories import Inventories
from openscope.interfaces.api.workspace.reporting import Reporting
from openscope.interfaces.api.workspace.retention import Retention


@dataclass
class Workspace:
    """Explicit feature handles; no delegated service methods or dynamic forwarding."""

    catalog: Catalog
    inventories: Inventories
    classification: Classification
    reporting: Reporting
    demo: Demo
    assurance: Assurance
    consolidation: Consolidation
    retention: Retention


def create_workspace(settings: Settings) -> Workspace:
    """Preserve registry/rules construction order and defer all optional demo effects."""
    demo = Demo(settings)
    catalog = Catalog(settings, demo._demo_file)
    retention = Retention(settings)
    inventories = Inventories(catalog, retention)
    classification = Classification(catalog, inventories, retention)
    demo.bind(inventories, classification)
    return Workspace(
        catalog,
        inventories,
        classification,
        Reporting(inventories),
        demo,
        Assurance(),
        Consolidation(),
        retention,
    )
