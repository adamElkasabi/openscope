"""Temporary transport translation while security adapters retain their old HTTP errors."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

from openscope.identity.application.models import FailureKind, IdentityFailure

_STATUS = {
    FailureKind.INVALID: 400,
    FailureKind.UNAUTHENTICATED: 401,
    FailureKind.FORBIDDEN: 403,
    FailureKind.MISSING: 404,
    FailureKind.CONFLICT: 409,
    FailureKind.THROTTLED: 429,
    FailureKind.UNAVAILABLE: 503,
}
_KIND = {value: key for key, value in _STATUS.items()}


@contextmanager
def identity_errors() -> Iterator[None]:
    """Translate application failures at the existing HTTP boundary only."""
    try:
        yield
    except IdentityFailure as error:
        headers = {"Retry-After": str(error.retry_after)} if error.retry_after is not None else None
        raise HTTPException(_STATUS[error.kind], error.detail, headers=headers) from None


@contextmanager
def identity_errors_from_security() -> Iterator[None]:
    """Adapt only known legacy security HTTP failures until the concrete 9c extraction."""
    try:
        yield
    except HTTPException as error:
        if error.status_code not in _KIND:
            raise
        raise IdentityFailure(_KIND[error.status_code], error.detail) from None
