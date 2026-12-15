"""Temporary allocation-policy error mapping at the existing API boundary."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from openscope.suppliers.domain.models import AllocationFailure, AllocationFailureKind


@contextmanager
def allocation_errors() -> Iterator[None]:
    """Map only existing allocation policy failures; other exceptions still propagate."""
    try:
        yield
    except AllocationFailure as error:
        status = {
            AllocationFailureKind.INVALID: 422,
            AllocationFailureKind.MISSING: 404,
            AllocationFailureKind.CONFLICT: 409,
        }[error.kind]
        raise HTTPException(status, error.detail) from None
