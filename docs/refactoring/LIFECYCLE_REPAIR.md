# Single-process lifecycle prerequisite — passed

This increment follows `c41276e` and supersedes only the earlier **blocked normal
pytest gate**, not the historical evidence in `BASELINE_REPAIR.md`.

## Diagnosis and repair

FastAPI 0.167.0 stores callable classifications in three process-global LRU caches.
Their strong identity keys retain app-local route functions and service closures.
Garbage collection alone cannot release these roots. In 19 API/protection tests,
services/registries grew to 19, factors to 177,897, RSS approximately 146 → 918 MiB,
even though FastAPI objects were collected. This is bounded framework-cache
retention, not proof of an unbounded production leak. Repeated app factories are
the relevant test lifecycle; production classifiers have not been monkeypatched.

`tests/support_resources.py` explicitly evicts only derived callable-classification
booleans at teardown and then collects. It leaves dependency results, tenant/request
caches and production code untouched. Versions without these private caches simply
collect; recognized but non-clearable caches fail loudly. New or renamed retaining
caches are guarded by actual discarded-app weak-reference tests, not cache counts.
Remove/adapt this integration when the framework changes, rerunning regressions.

## Regressions and gates

- Regression first run **1 failed / 1 passed** with GC-only cleanup: discarded
  service/registry references were still alive.
- After repair **21 passed** (2 lifecycle + 19 API/protection).
- Live app still responds with identical metadata after eviction; service and
  registry identities are unchanged. Discarded services and registries release.
- Repeated 19-case probe: services/registries/factors/engines zero after each
  teardown; final RSS approximately **197 MiB** (201,744 kB), not 918 MiB.
- **Normal single-process `python -m pytest`: 449 passed in 66.56 seconds,
  zero skipped/failed/errors**, including all 8 actual PostgreSQL tests using
  restricted NOBYPASSRLS runtime roles. No per-file runner or allocator workaround.
- Ruff check/format passed (113 files); strict `mypy src tests` passed (85 files).

Evidence: logs, probe measurements and full JUnit (local artifact: `evidence/lifecycle/`; see [evidence policy](EVIDENCE_POLICY.md)).
No production/frontend/reference inputs changed. The demo on port 8000 was untouched.
No architecture migration, reporting edition control or new lineage workflow is
claimed in this prerequisite commit. Hosted CI has not been run.
