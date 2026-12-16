"""HTTP error mappings and handler registration; business failures remain owned inward."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from openscope.identity.application.models import FailureKind, IdentityFailure
from openscope.shared.errors import OpenScopeError
from openscope.suppliers.application.models import SupplierFailure, SupplierFailureKind
from openscope.suppliers.domain.models import AllocationFailure, AllocationFailureKind
from openscope.workspace.application.errors import NotFound

_IDENTITY_STATUS = {
    FailureKind.INVALID: 400,
    FailureKind.UNAUTHENTICATED: 401,
    FailureKind.FORBIDDEN: 403,
    FailureKind.MISSING: 404,
    FailureKind.CONFLICT: 409,
    FailureKind.THROTTLED: 429,
    FailureKind.UNAVAILABLE: 503,
}

_IDENTITY_KIND = {value: key for key, value in _IDENTITY_STATUS.items()}


@contextmanager
def identity_errors() -> Iterator[None]:
    """Translate application failures at the existing HTTP boundary only."""
    try:
        yield
    except IdentityFailure as error:
        headers = {"Retry-After": str(error.retry_after)} if error.retry_after is not None else None
        raise HTTPException(_IDENTITY_STATUS[error.kind], error.detail, headers=headers) from None


@contextmanager
def identity_errors_from_security() -> Iterator[None]:
    """Adapt only known legacy HTTP failures until canonical composition replaces this bridge."""
    try:
        yield
    except HTTPException as error:
        if error.status_code not in _IDENTITY_KIND:
            raise
        raise IdentityFailure(_IDENTITY_KIND[error.status_code], error.detail) from None


_SUPPLIER_STATUS = {
    SupplierFailureKind.TOO_LARGE: 413,
    SupplierFailureKind.UNSUPPORTED: 415,
    SupplierFailureKind.INVALID: 422,
    SupplierFailureKind.MISSING: 404,
    SupplierFailureKind.CONFLICT: 409,
    SupplierFailureKind.FORBIDDEN: 403,
    SupplierFailureKind.UNAVAILABLE: 503,
}

_SUPPLIER_KIND = {status: kind for kind, status in _SUPPLIER_STATUS.items()}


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
        raise HTTPException(_SUPPLIER_STATUS[error.kind], error.detail) from None


@contextmanager
def supplier_errors_from_legacy() -> Iterator[None]:
    """Bridge known old helper failures until canonical adapters replace this seam."""
    try:
        yield
    except HTTPException as error:
        if error.status_code not in _SUPPLIER_KIND:
            raise
        raise SupplierFailure(_SUPPLIER_KIND[error.status_code], error.detail) from None


def register_handlers(app: FastAPI) -> None:
    """Register the four original exception handlers without altering their precedence."""

    @app.exception_handler(NotFound)
    async def _not_found(_: Request, exc: NotFound) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(OpenScopeError)
    async def _bad_input(_: Request, exc: OpenScopeError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(IntegrityError)
    async def _conflict(_: Request, _exc: IntegrityError) -> JSONResponse:
        return JSONResponse(
            status_code=409,
            content={"detail": "Conflicting or referenced record; refresh and retry"},
        )

    @app.exception_handler(StaleDataError)
    async def _identity_race(_: Request, _exc: StaleDataError) -> JSONResponse:
        return JSONResponse(
            status_code=409, content={"detail": "Concurrent action; refresh and retry"}
        )
