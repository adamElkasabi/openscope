"""Native use-case order/failure tests using only explicit fake consumed dependencies."""

from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from typing import Any, TypeVar, cast
from unittest.mock import MagicMock, patch

import pytest

from openscope.accounting.domain.calculator import BatchResult
from openscope.classify.domain.memory import SupplierMemory
from openscope.factors.domain.registry import FactorRegistry
from openscope.infrastructure.files import workspace_uploads
from openscope.workspace.application import classification, inventories, retention
from openscope.workspace.application.errors import NotFound
from openscope.workspace.application.ports import (
    Analytics,
    ClassificationStore,
    InventoryStore,
    RetentionStore,
)

T = TypeVar("T")


def record(events: list[str], name: str, result: T) -> T:
    events.append(name)
    return result


@pytest.mark.parametrize(
    "internal,use_llm", [(False, False), (True, False), (False, True), (True, True)]
)
def test_classification_preserves_validation_read_llm_memory_stage_commit_prune_order(
    internal: bool, use_llm: bool
) -> None:
    events: list[str] = []
    store = MagicMock(spec=ClassificationStore)
    store.memory.side_effect = lambda: record(events, "memory", SupplierMemory())
    store.stage.side_effect = lambda **kwargs: record(events, "stage", SimpleNamespace(id=7))
    store.commit.side_effect = lambda: events.append("commit")
    llm = MagicMock()
    llm.model = "synthetic"
    llm.usage = SimpleNamespace(
        requests=1,
        input_tokens=2,
        cache_read_input_tokens=3,
        output_tokens=4,
        failed_batches=["synthetic failure"],
    )
    result = classification.create(
        store,
        b"synthetic",
        name="Synthetic",
        threshold=0.85,
        use_llm=use_llm,
        currency=None,
        internal=internal,
        check_name=lambda name: events.append("name"),
        read=lambda value, currency: record(events, "read", []),
        llm_factory=lambda: record(events, "llm", llm),
        classify=lambda lines, memory, llm, threshold: record(events, "classify", []),
        prune=lambda: events.append("prune"),
    )
    assert result.id == 7
    assert events == ([] if internal else ["name"]) + ["read"] + (["llm"] if use_llm else []) + [
        "memory",
        "classify",
        "stage",
        "commit",
        "prune",
    ]
    assert store.stage.call_args.kwargs["used_llm"] == use_llm
    assert store.stage.call_args.kwargs["llm_usage"] == (
        {
            "model": "synthetic",
            "requests": 1,
            "input_tokens": 2,
            "cache_read_input_tokens": 3,
            "output_tokens": 4,
            "failed_batches": ["synthetic failure"],
        }
        if use_llm
        else {}
    )


@pytest.mark.parametrize(
    "failure", ["name", "read", "llm", "memory", "classify", "stage", "commit", "prune"]
)
def test_classification_stops_at_original_failure_point_and_never_adds_rollback(
    failure: str,
) -> None:
    events: list[str] = []

    def step(name: str, result: Any = None) -> Any:
        events.append(name)
        if name == failure:
            raise RuntimeError("synthetic")
        return result

    store = MagicMock(spec=ClassificationStore)
    store.memory.side_effect = lambda: step("memory", SupplierMemory())
    store.stage.side_effect = lambda **kwargs: step("stage", SimpleNamespace(id=1))
    store.commit.side_effect = lambda: step("commit")
    llm = MagicMock()
    with pytest.raises(RuntimeError, match="synthetic"):
        classification.create(
            store,
            b"synthetic",
            name="Synthetic",
            threshold=0.85,
            use_llm=True,
            currency=None,
            check_name=lambda name: step("name"),
            read=lambda *args: step("read", []),
            llm_factory=lambda: step("llm", llm),
            classify=lambda *args: step("classify", []),
            prune=lambda: step("prune"),
        )
    expected = ["name", "read", "llm", "memory", "classify", "stage", "commit", "prune"]
    assert events == expected[: expected.index(failure) + 1]
    assert not hasattr(store, "rollback")


@pytest.mark.parametrize(
    "public,rows", [(False, False), (False, True), (True, False), (True, True)]
)
def test_retention_queries_inventories_then_runs_and_only_commits_deletions(
    public: bool, rows: bool
) -> None:
    events: list[str] = []
    store = MagicMock(spec=RetentionStore)
    store.visitor_inventories.side_effect = lambda keep: record(
        events, "inventories", ["i"] if rows else []
    )
    store.visitor_runs.side_effect = lambda keep: record(events, "runs", ["r"] if rows else [])
    store.delete.side_effect = lambda row: events.append("delete-" + row)
    store.commit.side_effect = lambda: events.append("commit")
    retention.prune(store, configuration=SimpleNamespace(public_demo=public, demo_max_uploads=1))
    assert events == (
        []
        if not public
        else ["inventories", "runs"] + (["delete-i", "delete-r", "commit"] if rows else [])
    )


@pytest.mark.parametrize("failure", ["none", "read", "create", "prune"])
def test_inventory_upload_keeps_creation_before_prune_and_propagates_failures(failure: str) -> None:
    events: list[str] = []

    def step(name: str, result: Any = None) -> Any:
        events.append(name)
        if failure == name:
            raise RuntimeError("synthetic")
        return result

    kwargs = dict(
        read=lambda value: step("read", []),
        create_inventory=lambda **kwargs: step("create", SimpleNamespace(id=1)),
        prune=lambda: step("prune"),
        name="Synthetic",
        gwp_set="AR6",
        reporting_year=2025,
    )
    if failure == "none":
        inventories.from_csv(b"synthetic", **cast(Any, kwargs))
    else:
        with pytest.raises(RuntimeError, match="synthetic"):
            inventories.from_csv(b"synthetic", **cast(Any, kwargs))
    expected = ["read", "create", "prune"]
    assert events == expected[: 3 if failure == "none" else expected.index(failure) + 1]


@pytest.mark.parametrize("kind", ["inventory", "classification"])
def test_missing_lookup_diagnostics_remain_transport_independent(kind: str) -> None:
    store = MagicMock()
    store.get.return_value = None
    with pytest.raises(NotFound) as caught:
        if kind == "inventory":
            inventories.lookup(store, 9)
        else:
            classification.lookup(store, 9)
    assert str(caught.value) == (
        "Inventory 9 not found" if kind == "inventory" else "Classification run 9 not found"
    )


@pytest.mark.parametrize("failed", [True, False])
def test_temporary_upload_cleanup_retains_original_finally_on_parse_result_or_failure(
    failed: bool,
) -> None:
    with TemporaryDirectory(dir="/var/tmp") as folder:
        path = Path(folder) / "synthetic.csv"

        def save(value: bytes) -> Path:
            path.write_bytes(value)
            return path

        def read(value: Path) -> bytes:
            assert value.read_bytes() == b"synthetic"
            if failed:
                raise RuntimeError("synthetic")
            return b"parsed"

        if failed:
            with pytest.raises(RuntimeError, match="synthetic"):
                workspace_uploads.read_csv(b"synthetic", save=save, read=read)
        else:
            assert workspace_uploads.read_csv(b"synthetic", save=save, read=read) == b"parsed"
        assert not path.exists()


@pytest.mark.parametrize("failure", ["none", "calculate", "stage", "commit"])
def test_inventory_calculation_stage_commit_boundaries(failure: str) -> None:
    events: list[str] = []
    batch = BatchResult(results=[], errors=[])
    store = MagicMock(spec=InventoryStore)

    def step(name: str, result: Any = None) -> Any:
        events.append(name)
        if failure == name:
            raise RuntimeError("synthetic")
        return result

    store.stage.side_effect = lambda **kwargs: step("stage", SimpleNamespace(id=1))
    store.commit.side_effect = lambda: step("commit")
    calc = MagicMock()
    calc.calculate_many.side_effect = lambda values: step("calculate", batch)
    analytics = cast(
        Analytics, SimpleNamespace(hotspots=[], errors=[], model_dump=lambda **kwargs: {})
    )
    with patch.object(inventories, "Calculator", return_value=calc):

        def run() -> None:
            inventories.create(
                store,
                FactorRegistry([]),
                lambda inv, batch: step("analytics", analytics),
                name="Synthetic",
                source="upload",
                activities=[],
                gwp_set="AR6",
                reporting_year=2025,
            )

        if failure == "none":
            run()
        else:
            with pytest.raises(RuntimeError, match="synthetic"):
                run()
    expected = ["calculate", "analytics", "stage", "commit"]
    assert events == expected[: 4 if failure == "none" else expected.index(failure) + 1]


def test_disabled_retention_does_not_even_read_the_live_upload_cap() -> None:
    class Configuration:
        public_demo = False

        @property
        def demo_max_uploads(self) -> int:
            raise AssertionError("cap read before original public-demo guard")

    store = MagicMock(spec=RetentionStore)
    retention.prune(store, configuration=Configuration())
    assert store.mock_calls == []
