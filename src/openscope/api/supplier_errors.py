"""Temporary allocation-policy error mapping at the existing API boundary."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from openscope.suppliers.application.models import SupplierFailure, SupplierFailureKind
from openscope.suppliers.domain.models import AllocationFailure, AllocationFailureKind

_STATUS = {
    SupplierFailureKind.TOO_LARGE: 413,
    SupplierFailureKind.UNSUPPORTED: 415,
    SupplierFailureKind.INVALID: 422,
    SupplierFailureKind.MISSING: 404,
    SupplierFailureKind.CONFLICT: 409,
    SupplierFailureKind.FORBIDDEN: 403,
    SupplierFailureKind.UNAVAILABLE: 503,
}
_KIND = {status: kind for kind, status in _STATUS.items()}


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


@contextmanager
def supplier_errors() -> Iterator[None]:
    """Map only consumed supplier application failures at the HTTP boundary."""
    try:
        yield
    except SupplierFailure as error:
        raise HTTPException(_STATUS[error.kind], error.detail) from None


@contextmanager
def supplier_errors_from_legacy() -> Iterator[None]:
    """Bridge known old helper failures until canonical adapters replace this seam."""
    try:
        yield
    except HTTPException as error:
        if error.status_code not in _KIND:
            raise
        raise SupplierFailure(_KIND[error.status_code], error.detail) from None
