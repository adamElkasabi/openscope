"""Load the existing packaged classification exclusion rules without changing data."""

from importlib import resources

from openscope.classify.domain.rules import RuleSet
from openscope.infrastructure.files.classification_rules import read_rule_rows

__all__ = ["load_default_rules"]


def load_default_rules() -> RuleSet:
    """Return the historical ordered bundled rules through the CSV parser.

    Returns:
        Canonical in-memory rules for spend that is not a Scope 3 purchase.

    Raises:
        OSError: The packaged CSV cannot be read.
    """
    ref = resources.files("openscope.classify").joinpath("default_rules.csv")
    return RuleSet(
        read_rule_rows(ref.read_text(encoding="utf-8").splitlines(), "default_rules.csv")
    )
