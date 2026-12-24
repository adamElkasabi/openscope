"""Pre-10b synthetic HTTP/SQLite supplier workflows; never send mail or invoke real AV."""

from __future__ import annotations

import copy
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast
from unittest.mock import patch

from cryptography.fernet import Fernet
from sqlalchemy import Table, select

from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.security import passwords as auth__passwords
from tests.support.builders.suppliers import allocation, build_setup, inventory, submission
from tests.support.contracts.identity_workflows import synthetic_hash, synthetic_matches
from tests.support.framework.resources import release_application_test_resources

NOW = 1800000000.0


def normalize(value: Any) -> Any:
    """Normalize only generated audit dates, retaining periods, IDs, hashes and amounts."""
    if isinstance(value, dict):
        return {key: normalize(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [normalize(item) for item in value]
    if hasattr(value, "isoformat"):
        return "<generated-date>"
    if isinstance(value, str) and len(value) > 19 and value[4:5] == "-" and value[10:11] == "T":
        return "<generated-date>"
    return value


def probe(case: dict[str, Any]) -> dict[str, Any]:
    """Retain complete responses, decrypted persisted mail/evidence and all supplier state."""
    with TemporaryDirectory(prefix="supplier-workflows-", dir="/var/tmp") as folder:
        counter = 0

        def hex_token(size: int) -> str:
            nonlocal counter
            counter += 1
            return f"{counter:0{size * 2}x}"

        def url_token(size: int) -> str:
            nonlocal counter
            counter += 1
            return f"synthetic-token-{counter:032}"

        database = None
        try:
            with ExitStack() as stack:
                stack.enter_context(patch("time.time", return_value=NOW))
                stack.enter_context(patch("secrets.token_hex", side_effect=hex_token))
                stack.enter_context(patch("secrets.token_urlsafe", side_effect=url_token))
                stack.enter_context(patch.object(auth__passwords, "password_hash", synthetic_hash))
                stack.enter_context(
                    patch.object(auth__passwords, "password_matches", synthetic_matches)
                )
                config, app, owner, other, portal, user, _ = build_setup(Path(folder))
                database = app.state.database
                key = config.security_key
                assert key is not None
                cipher = Fernet(key.encode())
                responses: list[dict[str, Any]] = []

                def request(client: Any, method: str, path: str, **kwargs: Any) -> Any:
                    try:
                        response = client.request(method, path, **kwargs)
                        body = response.json()
                        responses.append({"status": response.status_code, "body": normalize(body)})
                        return body
                    except Exception as error:
                        responses.append({"error": type(error).__name__, "message": str(error)})
                        return {}

                mode = case["name"]
                for name, value in case.get("settings", {}).items():
                    setattr(config, name, value)
                invited = request(
                    owner,
                    "POST",
                    "/api/supplier-requests",
                    json={
                        "supplier": "Steel Ltd",
                        "email": "supplier@example.test",
                        "reporting_year": 2025,
                        "delivery": case.get("delivery", "manual"),
                    },
                )
                rid = invited.get("id", 1)
                base = f"/api/supplier-requests/{rid}"
                token = invited.get("portal_path", "#token=missing").split("token=")[-1]
                headers = {"Authorization": "Bearer " + token}
                request(owner, "GET", "/api/supplier-requests")
                request(other, "GET", base + "/history")
                if invited.get("id"):
                    request(portal, "GET", "/api/supplier-portal/request", headers=headers)
                if mode in {"manual", "email", "bad-mail-key", "missing-mail-host"}:
                    pass
                elif mode == "rotate-revoke":
                    rotated = request(
                        owner,
                        "POST",
                        base + "/delivery",
                        json={"delivery": "email", "expires_in_days": 2},
                    )
                    request(portal, "GET", "/api/supplier-portal/request", headers=headers)
                    current = {
                        "Authorization": "Bearer " + rotated["portal_path"].split("token=")[-1]
                    }
                    request(portal, "GET", "/api/supplier-portal/request", headers=current)
                    request(owner, "POST", base + "/revoke")
                    request(portal, "GET", "/api/supplier-portal/request", headers=current)
                    request(owner, "POST", base + "/delivery", json={"delivery": "manual"})
                elif mode == "review-unsubmitted":
                    request(
                        owner,
                        "POST",
                        base + "/review",
                        json={"decision": "accepted", "note": "Reviewed synthetic statement"},
                    )
                else:
                    evidence_ids: list[Any] = []
                    if mode in {
                        "dirty-evidence",
                        "revisions",
                        "apply-reverse",
                        "stale-preview",
                        "missing-evidence",
                        "withdraw-historical",
                    }:
                        file = request(
                            portal,
                            "POST",
                            "/api/supplier-portal/evidence",
                            headers=headers,
                            files={
                                "file": (
                                    "reference.txt",
                                    b"Synthetic annual evidence",
                                    "text/plain",
                                )
                            },
                        )
                        evidence_ids = [file["id"]]
                        if mode != "dirty-evidence":
                            with database.sessions() as session:
                                db__sessions.bind_tenant(session, user["workspace_id"])
                                evidence = session.get(db__models.SupplierEvidence, file["id"])
                                assert evidence is not None
                                evidence.status = "clean"
                                session.commit()
                    payload = submission(evidence_ids)
                    if mode == "legacy":
                        for name in ["period_start", "period_end", "boundary_description"]:
                            payload.pop(name)
                    if mode == "wrong-period":
                        payload["period_end"] = "2025-06-30"
                    if mode == "missing-evidence":
                        payload["evidence_ids"] = ["unavailable"]
                    submitted = request(
                        portal,
                        "POST",
                        "/api/supplier-portal/request",
                        headers=headers,
                        json=payload,
                    )
                    current = request(owner, "GET", "/api/supplier-requests")[0]
                    review = {
                        "decision": "accepted",
                        "note": "Reviewed synthetic statement",
                        "submission_id": current["current_submission_id"],
                        "expected_version": current["version"],
                    }
                    if mode == "legacy" or mode == "missing-review-stamps":
                        review.pop("submission_id")
                        review.pop("expected_version")
                    elif mode == "stale-review":
                        review["expected_version"] = current["version"] - 1
                    elif mode == "wrong-revision":
                        review["submission_id"] = 99999
                    elif mode in {"revisions", "withdraw-historical"}:
                        review["decision"] = "changes_requested"
                    if submitted.get("status") == "submitted":
                        request(other, "POST", base + "/review", json=review)
                        request(owner, "POST", base + "/review", json=review)
                        request(portal, "GET", "/api/supplier-portal/request", headers=headers)
                        if mode == "revisions":
                            request(
                                portal,
                                "POST",
                                "/api/supplier-portal/request",
                                headers=headers,
                                json=submission(evidence_ids, scope1_tco2e=80),
                            )
                            request(owner, "POST", base + "/review", json=review)
                            current = request(owner, "GET", "/api/supplier-requests")[0]
                            review.update(
                                decision="accepted",
                                expected_version=current["version"],
                                submission_id=current["current_submission_id"],
                            )
                            request(owner, "POST", base + "/review", json=review)
                        elif mode == "withdraw-historical":
                            request(
                                portal,
                                "POST",
                                f"/api/supplier-portal/evidence/{evidence_ids[0]}/withdraw",
                                headers=headers,
                            )
                        elif mode in {"apply-reverse", "stale-preview"}:
                            inv = inventory(owner)
                            body = allocation(inv["id"], current["current_submission_id"])
                            preview = request(
                                owner, "POST", base + "/incorporation/preview", json=body
                            )
                            if mode == "stale-preview":
                                body["approval_note"] = (
                                    "Changed input invalidates original approval"
                                )
                            applied = request(
                                owner,
                                "POST",
                                base + "/incorporation",
                                json=body | {"preview_token": preview["preview_token"]},
                            )
                            if "inventory_id" in applied:
                                request(
                                    owner,
                                    "POST",
                                    base + "/incorporation",
                                    json=body | {"preview_token": preview["preview_token"]},
                                )
                                request(
                                    owner,
                                    "GET",
                                    f"/api/inventories/{applied['inventory_id']}/lines",
                                )
                                reverse = {
                                    "inventory_id": applied["inventory_id"],
                                    "incorporation_event_id": applied["incorporation_event_id"],
                                    "reason": "Synthetic allocation evidence revised",
                                }
                                restored = request(
                                    owner, "POST", base + "/incorporation/reverse", json=reverse
                                )
                                request(
                                    owner,
                                    "GET",
                                    f"/api/inventories/{restored['inventory_id']}/lines",
                                )
                                request(
                                    owner,
                                    "POST",
                                    base + "/incorporation/reverse",
                                    json=reverse | {"inventory_id": restored["inventory_id"]},
                                )
                        else:
                            request(
                                portal,
                                "POST",
                                "/api/supplier-portal/request",
                                headers=headers,
                                json=payload,
                            )
                request(owner, "GET", base + "/history")
                saved: dict[str, Any] = {}
                with database.engine.connect() as connection:
                    for model in [
                        db__models.SupplierRequest,
                        db__models.SupplierCapability,
                        db__models.SupplierEvent,
                        db__models.SupplierEvidence,
                        db__models.SupplierQuota,
                        db__models.SupplierInventoryState,
                        db__models.SupplierInventoryLink,
                        db__models.MailOutbox,
                        db__models.Inventory,
                        db__models.ResultLine,
                    ]:
                        table = cast(Table, model.__table__)
                        rows = [
                            dict(row)
                            for row in connection.execute(
                                select(table).order_by(*table.primary_key.columns)
                            ).mappings()
                        ]
                        for row in rows:
                            if "ciphertext" in row:
                                value = row["ciphertext"]
                                row["ciphertext"] = (
                                    cipher.decrypt(
                                        value.encode() if isinstance(value, str) else value
                                    ).decode()
                                    if value
                                    else ""
                                )
                        saved[model.__name__] = normalize(rows)
                return {"responses": responses, "persisted": copy.deepcopy(saved)}
        finally:
            if database is not None:
                database.engine.dispose()
            release_application_test_resources()


def cases() -> list[dict[str, Any]]:
    """Existing workflow variants only; no new functionality or customer inputs."""
    return [
        {"name": name, "delivery": "email" if name in {"email", "rotate-revoke"} else "manual"}
        for name in [
            "manual",
            "email",
            "rotate-revoke",
            "review-unsubmitted",
            "explicit",
            "legacy",
            "missing-review-stamps",
            "stale-review",
            "wrong-revision",
            "dirty-evidence",
            "wrong-period",
            "missing-evidence",
            "revisions",
            "withdraw-historical",
            "apply-reverse",
            "stale-preview",
        ]
    ] + [
        {"name": "bad-mail-key", "delivery": "email", "settings": {"security_key": "bad"}},
        {"name": "missing-mail-host", "delivery": "email", "settings": {"smtp_host": None}},
    ]
