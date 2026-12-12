"""Resource cleanup for independently constructed application instances in tests.

FastAPI 0.167.0 caches callable classification by strong identity. Factory-local
route functions then retain their service closures beyond the lifetime of the app.
Evict only these derived booleans between tests; do not replace dependency execution,
patch production classifiers, or change request/security caches and their semantics.
"""

import gc
from typing import Protocol, runtime_checkable

_CLASSIFICATION_CACHES = (
    "_is_gen_callable_cached",
    "_is_async_gen_callable_cached",
    "_is_coroutine_callable_cached",
)


@runtime_checkable
class _ClearableCache(Protocol):
    def cache_clear(self) -> None: ...


def release_application_test_resources() -> None:
    """Release framework classification references to discarded test applications.

    Older supported FastAPI versions without these caches require only collection.
    Private framework integration is isolated here and protected by lifecycle tests:
    a renamed/new retaining cache must not silently restore the leak. Live app routes
    remain usable and recompute their unchanged classifications on the next access.

    Raises:
        RuntimeError: If a recognized framework cache no longer supports eviction.
    """
    from fastapi.dependencies import models

    for name in _CLASSIFICATION_CACHES:
        cached: object = getattr(models, name, None)
        if cached is None:
            continue
        if not isinstance(cached, _ClearableCache):
            raise RuntimeError(f"FastAPI callable cache is no longer clearable: {name}")
        cached.cache_clear()
    gc.collect()
