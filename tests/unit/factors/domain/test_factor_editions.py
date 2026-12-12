"""Edition selection is a direct policy function, not a repository or use case."""

import pytest

from openscope.factors.domain.edition import choose_edition, edition_key, generic_id
from openscope.shared.errors import FactorError


@pytest.mark.parametrize(
    ("identifier", "expected"),
    [
        ("DESNZ-2025-A-B", ("DESNZ-A-B", 2025)),
        ("x1-1999-A", ("x1-A", 1999)),
        ("USEEIO-1.3-A", None),
        ("DESNZ-2100-A", None),
        ("DESNZ-1899-A", None),
        ("2025-A", None),
        ("PLAIN", None),
    ],
)
def test_only_year_shaped_ids_form_editions(
    identifier: str, expected: tuple[str, int] | None
) -> None:
    assert edition_key(identifier) == expected
    assert generic_id(identifier) == (expected[0] if expected else identifier)


@pytest.mark.parametrize(
    ("year", "identifier", "note"),
    [
        (None, "X-2026-A", "Edition: 2026 (latest; the activity has no year)"),
        (2025, "X-2025-A", "Edition: 2025, matching the activity year"),
        (2028, "X-2026-A", "WARNING: no 2028 edition of X-A; using 2026, the latest earlier one"),
        (
            2019,
            "X-2024-A",
            "WARNING: no 2019 or earlier edition of X-A; using 2024, the earliest available",
        ),
    ],
)
def test_fallback_order_and_exact_audit_wording(
    year: int | None, identifier: str, note: str
) -> None:
    editions = {2026: "X-2026-A", 2024: "X-2024-A", 2025: "X-2025-A"}
    assert choose_edition("X-A", editions, year) == (identifier, note)
    assert list(editions) == [2026, 2024, 2025]


def test_missing_editions_are_explicit_errors() -> None:
    with pytest.raises(FactorError, match="Unknown factor_id 'X-A'"):
        choose_edition("X-A", {}, 2025)
