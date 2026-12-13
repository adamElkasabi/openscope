"""Compatibility aliases for planning target policy, values and output adapters."""

from openscope.infrastructure.serialization.planning_targets import _share as _share
from openscope.infrastructure.serialization.planning_targets import _t as _t
from openscope.infrastructure.serialization.planning_targets import to_csv as to_csv
from openscope.infrastructure.serialization.planning_targets import to_json as to_json
from openscope.infrastructure.serialization.planning_targets import to_markdown as to_markdown
from openscope.planning.domain.target_models import LeverContribution as LeverContribution
from openscope.planning.domain.target_models import Milestone as Milestone
from openscope.planning.domain.target_models import Target as Target
from openscope.planning.domain.target_models import TargetDisclosure as TargetDisclosure
from openscope.planning.domain.targets import FIRST_MILESTONE as FIRST_MILESTONE
from openscope.planning.domain.targets import MILESTONE_STEP as MILESTONE_STEP
from openscope.planning.domain.targets import SCOPE3_MATERIALITY as SCOPE3_MATERIALITY
from openscope.planning.domain.targets import TITLE as TITLE
from openscope.planning.domain.targets import _ambition as _ambition
from openscope.planning.domain.targets import _basis as _basis
from openscope.planning.domain.targets import _checks as _checks
from openscope.planning.domain.targets import _gases as _gases
from openscope.planning.domain.targets import _milestone_years as _milestone_years
from openscope.planning.domain.targets import build as build
from openscope.shared.validation import Check as Check
from openscope.shared.validation import Level as Level

__all__ = ["TargetDisclosure", "build", "to_csv", "to_json", "to_markdown"]
