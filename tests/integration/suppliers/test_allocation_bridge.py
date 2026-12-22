"""Only allocation-policy failures are mapped at the existing HTTP boundary."""

import pytest
from fastapi import HTTPException

from openscope.interfaces.api.error_mapping import allocation_errors as allocation_errors
from openscope.suppliers.domain.models import AllocationFailure, AllocationFailureKind


@pytest.mark.parametrize(
    ("kind", "status"),
    [
        (AllocationFailureKind.INVALID, 422),
        (AllocationFailureKind.MISSING, 404),
        (AllocationFailureKind.CONFLICT, 409),
    ],
)
def test_allocation_error_mapping(kind: AllocationFailureKind, status: int) -> None:
    with pytest.raises(HTTPException) as error, allocation_errors():
        raise AllocationFailure(kind, "unchanged diagnostic")
    assert error.value.status_code == status and error.value.detail == "unchanged diagnostic"
    assert error.value.headers is None


def test_unexpected_allocation_failure_is_not_hidden() -> None:
    original = RuntimeError("unexpected")
    with pytest.raises(RuntimeError) as error, allocation_errors():
        raise original
    assert error.value is original
