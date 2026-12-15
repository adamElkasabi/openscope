"""Independent port-level supplier workflow references; no HTTP, ORM, network or ambient clock."""

from datetime import date
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import Mock

import pytest

from openscope.suppliers.application import commands, incorporation, requests, submissions
from openscope.suppliers.application.models import (
    SupplierContext,
    SupplierFailure,
    SupplierFailureKind,
)
from openscope.suppliers.application.ports import Store


def setup_context() -> tuple[SupplierContext, Any, Any]:
    row = SimpleNamespace(
        id=7,
        tenant_id="tenant",
        supplier="Synthetic steel",
        email="s@example.test",
        reporting_year=2025,
        token_hash="old-hash",
        expires_at=5000.0,
        status="submitted",
        submission={"period_basis": "explicit"},
        review=None,
        version=3,
        current_submission_id=9,
        delivery_mail_id=None,
    )
    store = Mock(spec=Store)
    store.owned.return_value = row
    store.project.return_value = {"id": 7}
    store.attached.return_value = []
    store.add_request.return_value = row
    store.add_mail.return_value = SimpleNamespace(id=4)
    store.tenant_id.return_value = "tenant"

    def event(*args: Any) -> Any:
        row.version += 1
        return SimpleNamespace(id=10)

    store.event.side_effect = event
    security = Mock()
    security.digest.side_effect = lambda text: "digest:" + text
    security.encrypt.side_effect = lambda text: "encrypted:" + text
    entropy = Mock()
    entropy.token_urlsafe.return_value = "synthetic-token"
    entropy.compare_digest.return_value = True
    clock = Mock()
    clock.time.return_value = 1000.0
    timestamps = Mock()
    timestamps.now.return_value = "2025-12-31T12:00:00+00:00"
    config = SimpleNamespace(
        public_demo=False, auth_enabled=True, public_url="https://example.test/"
    )
    return (
        SupplierContext(cast(Store, store), security, entropy, clock, timestamps, config),
        row,
        store,
    )


def submission_command(explicit: bool = True) -> commands.Submission:
    return commands.Submission(
        {
            "scope1_tco2e": 100,
            "scope2_location_tco2e": 20,
            "scope3_tco2e": None,
            "evidence_ids": [],
            "methodology": "Independent reference",
        },
        date(2025, 1, 1) if explicit else None,
        date(2025, 12, 31) if explicit else None,
        [],
    )


@pytest.mark.parametrize("explicit", [False, True])
def test_submit_stages_event_then_updates_request_and_commits(explicit: bool) -> None:
    deps, row, store = setup_context()
    body = submission_command(explicit)
    result = submissions.submit(deps, row, body)
    assert result == {"status": "submitted", "submission_id": 10}
    assert [call[0] for call in store.method_calls] == ["editable", "attached", "event", "commit"]
    data = store.event.call_args.args[3]
    assert data["period_basis"] == ("explicit" if explicit else "request-year-legacy")
    assert data["period_start"] == "2025-01-01" and data["period_end"] == "2025-12-31"
    assert data["scope3_tco2e"] is None and data["evidence"] == []
    assert row.submission is data and row.review is None and row.current_submission_id == 10
    assert "submitted_at" not in body.payload


@pytest.mark.parametrize("status", ["quarantined", "rejected", "scan_error", "withdrawn"])
def test_submit_dirty_evidence_fails_before_timestamp_event_or_commit(status: str) -> None:
    deps, row, store = setup_context()
    store.attached.return_value = [SimpleNamespace(status=status)]
    with pytest.raises(SupplierFailure, match="clean malware scan") as error:
        submissions.submit(deps, row, submission_command())
    assert error.value.kind is SupplierFailureKind.CONFLICT
    assert [call[0] for call in store.method_calls] == ["editable", "attached"]
    cast(Mock, deps.timestamps).now.assert_not_called()
    assert row.submission == {"period_basis": "explicit"}


def test_submit_mismatching_year_is_rejected_after_attachment_check() -> None:
    deps, row, store = setup_context()
    body = commands.Submission({}, date(2024, 1, 1), date(2024, 12, 31), [])
    with pytest.raises(SupplierFailure, match="requested calendar year"):
        submissions.submit(deps, row, body)
    assert [call[0] for call in store.method_calls] == ["editable", "attached"]


@pytest.mark.parametrize(
    "problem",
    ["status", "version", "revision", "missing-both", "missing-version", "missing-revision"],
)
def test_review_guards_run_before_request_mutation(problem: str) -> None:
    deps, row, store = setup_context()
    version, revision = 3, 9
    if problem == "status":
        row.status = "invited"
    if problem == "version":
        version = 2
    if problem == "revision":
        revision = 8
    body = commands.Review(
        "accepted",
        "Independent review",
        None if problem in {"missing-both", "missing-revision"} else revision,
        None if problem in {"missing-both", "missing-version"} else version,
    )
    original_status = row.status
    with pytest.raises(SupplierFailure):
        submissions.review(deps, 7, body, lambda: "reviewer")
    assert row.status == original_status and row.review is None
    assert [call[0] for call in store.method_calls] == ["owned"]
    cast(Mock, deps.timestamps).now.assert_not_called()


@pytest.mark.parametrize("decision", ["accepted", "changes_requested"])
def test_review_copies_audit_before_commit_and_projects_after(decision: str) -> None:
    deps, row, store = setup_context()
    actor = Mock(return_value="reviewer")
    submissions.review(deps, 7, commands.Review(decision, "Independent review", 9, 3), actor)
    assert actor.call_count == 2
    assert [call[0] for call in store.method_calls] == ["owned", "event", "commit", "project"]
    audit = store.event.call_args.args[3]
    assert row.review == audit and row.review is not audit
    row.review["note"] = "Later working-state mutation"
    assert audit["note"] == "Independent review"
    assert audit["reviewer"] == "reviewer" and row.version == 4


def test_legacy_review_retains_omitted_stamp_compatibility() -> None:
    deps, row, store = setup_context()
    row.submission = {"period_basis": "request-year-legacy"}
    submissions.review(
        deps, 7, commands.Review("accepted", "Legacy review", None, None), lambda: "reviewer"
    )
    store.commit.assert_called_once()


@pytest.mark.parametrize("mode", ["demo", "shared"])
def test_email_readiness_precedes_private_deployment_gate(mode: str) -> None:
    deps, row, store = setup_context()
    config = cast(Any, deps.settings)
    config.public_demo, config.auth_enabled = mode == "demo", mode != "shared"
    with pytest.raises(SupplierFailure) as error:
        requests.queue_invitation(deps, row, "token")
    assert error.value.kind is SupplierFailureKind.FORBIDDEN
    cast(Mock, deps.security).mail_ready.assert_called_once()
    store.add_mail.assert_not_called()
    cast(Mock, deps.security).encrypt.assert_not_called()


def test_email_invitation_stages_without_sending_and_retains_commit_order() -> None:
    deps, row, store = setup_context()
    requests.invite(
        deps, commands.Invite(row.supplier, row.email, 2025, 2, "email"), lambda: "reviewer"
    )
    assert [call[0] for call in store.method_calls] == [
        "add_request",
        "flush",
        "tenant_id",
        "add_capability",
        "add_mail",
        "flush",
        "event",
        "commit",
        "project",
    ]
    mail = store.add_mail.call_args.kwargs
    assert mail["ciphertext"].startswith(
        "encrypted:You are invited to share 2025 emissions evidence"
    )
    assert "https://example.test/supplier-portal#token=synthetic-token" in mail["ciphertext"]
    assert mail["delivered_at"] is None and mail["attempts"] == 0 and row.delivery_mail_id == 4
    assert store.add_request.call_args.kwargs["expires_at"] == 173800
    cast(Mock, deps.entropy).token_urlsafe.assert_called_once_with(32)


@pytest.mark.parametrize("delivered", [None, 0.0, 999.0])
def test_cancellation_retains_is_none_semantics(delivered: float | None) -> None:
    deps, row, store = setup_context()
    row.delivery_mail_id = 4
    old = SimpleNamespace(delivered_at=delivered, expires_at=9999, ciphertext="secret")
    store.mail.return_value = old
    requests.cancel_mail(deps, row)
    assert row.delivery_mail_id is None
    assert (old.expires_at, old.ciphertext) == (
        (1000, "") if delivered is None else (9999, "secret")
    )


def test_revoked_rotation_does_not_generate_capability_or_cancel_mail() -> None:
    deps, row, store = setup_context()
    row.status = "revoked"
    with pytest.raises(SupplierFailure, match="cannot be reactivated"):
        requests.redeliver(deps, 7, commands.Delivery(2, "manual"), lambda: "reviewer")
    assert [call[0] for call in store.method_calls] == ["owned"]
    cast(Mock, deps.entropy).token_urlsafe.assert_not_called()


def test_stale_apply_stops_before_snapshot_or_lineage_mutation() -> None:
    deps, row, store = setup_context()
    cast(Mock, deps.entropy).compare_digest.return_value = False
    store.prepare.return_value = {"preview_token": "expected"}
    with pytest.raises(SupplierFailure, match="Preview is stale"):
        incorporation.apply(deps, 7, commands.Allocation(1, {}), "supplied", lambda: "reviewer")
    assert [call[0] for call in store.method_calls] == ["owned", "attached", "prepare"]
    cast(Mock, deps.entropy).compare_digest.assert_called_once_with("supplied", "expected")


@pytest.mark.parametrize(
    "problem", ["absent", "event", "missing-active-line", "restoration-collision"]
)
def test_reversal_guards_never_save_or_commit(problem: str) -> None:
    deps, row, store = setup_context()
    active = {
        "event_id": 5,
        "activity_id": "allocated",
        "removed": [{"activity": {"activity_id": "old"}}],
    }
    state = SimpleNamespace(allocations={} if problem == "absent" else {"7": active}, head_id=2)
    store.inventory.return_value = SimpleNamespace(id=2, name="Working")
    store.lineage.return_value = (1, state)
    store.snapshots.return_value = (
        []
        if problem == "missing-active-line"
        else [{"activity": {"activity_id": "allocated"}}, {"activity": {"activity_id": "old"}}]
    )
    with pytest.raises(SupplierFailure):
        incorporation.reverse(
            deps,
            7,
            commands.Reverse(2, 6 if problem == "event" else 5, "Reason"),
            lambda: "reviewer",
        )
    store.save_snapshot.assert_not_called()
    store.event.assert_not_called()
    store.commit.assert_not_called()


@pytest.mark.parametrize("workflow", ["invite", "review", "submit"])
def test_commit_failure_propagates_without_post_commit_projection(workflow: str) -> None:
    deps, row, store = setup_context()
    original = RuntimeError("synthetic commit failure")
    store.commit.side_effect = original
    with pytest.raises(RuntimeError) as error:
        if workflow == "invite":
            requests.invite(
                deps,
                commands.Invite(row.supplier, row.email, 2025, 2, "manual"),
                lambda: "reviewer",
            )
        elif workflow == "review":
            submissions.review(
                deps, 7, commands.Review("accepted", "Review", 9, 3), lambda: "reviewer"
            )
        else:
            submissions.submit(deps, row, submission_command())
    assert error.value is original
    store.project.assert_not_called()


def test_history_checks_ownership_before_querying_events() -> None:
    deps, _, store = setup_context()
    store.owned.side_effect = SupplierFailure(SupplierFailureKind.MISSING, "not found")
    with pytest.raises(SupplierFailure):
        requests.history(deps, 7)
    store.history.assert_not_called()
