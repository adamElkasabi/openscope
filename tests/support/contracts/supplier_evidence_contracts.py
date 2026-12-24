"""Synthetic pre-10c file validation, worker and HTTP/persisted evidence references."""

from __future__ import annotations

import stat
import subprocess
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast
from unittest.mock import patch

from sqlalchemy import Table, select

from openscope.infrastructure.files import evidence_effects as api__evidence_effects
from openscope.infrastructure.files import evidence_effects as evidence__evidence_effects
from openscope.infrastructure.files import supplier_scanner as scanner_adapter
from openscope.infrastructure.persistence.sqlalchemy import models as db__models
from openscope.infrastructure.persistence.sqlalchemy import sessions as db__sessions
from openscope.infrastructure.security import passwords as auth__passwords
from openscope.infrastructure.workers import scanning as evidence__scanning
from openscope.interfaces.api.error_mapping import supplier_errors
from tests.support.builders.suppliers import build_setup, headers, invite
from tests.support.contracts.identity_workflows import synthetic_hash, synthetic_matches
from tests.support.contracts.supplier_workflows import NOW, normalize
from tests.support.framework.resources import release_application_test_resources


def validation_cases() -> list[dict[str, Any]]:
    cases = [
        ("valid", "report.txt", "text/plain", b"Annual statement"),
        ("bom", "REPORT.TXT", "text/plain", b"\xef\xbb\xbfAnnual\n\tstatement\r"),
        ("unicode", "تقرير.txt", "text/plain", "Annual café".encode()),
        ("pdf", "report.pdf", "application/pdf", b"%PDF-1.4\nstatement\n%%EOF\n"),
        ("empty", "report.txt", "text/plain", b""),
        ("invalid-utf8", "report.txt", "text/plain", b"\xff"),
        ("binary", "report.txt", "text/plain", b"a\x00b"),
        ("del", "report.txt", "text/plain", b"a\x7fb"),
        ("mismatch", "report.txt", "application/pdf", b"annual"),
        ("unsupported", "report.exe", "application/octet-stream", b"MZ"),
        ("pdf-header", "report.pdf", "application/pdf", b"wrong\n%%EOF"),
        ("pdf-eof", "report.pdf", "application/pdf", b"%PDF-1.4 no end"),
        ("pdf-tail", "report.pdf", "application/pdf", b"%PDF-1.4 %%EOF" + b"x" * 1024),
    ]
    cases += [
        ("name-" + str(i), n, "text/plain", b"annual")
        for i, n in enumerate(
            [
                "",
                "../report.txt",
                "a\\b.txt",
                ".report.txt",
                "report.txt.",
                "report.txt ",
                "report\n.txt",
                "report\x7f.txt",
                "a" * 181 + ".txt",
                "<report>.txt",
                "a:b.txt",
            ]
        )
    ]
    cases += [
        ("markup-" + str(i), "report.txt", "text/plain", text)
        for i, text in enumerate(
            [
                b"  <!DOCTYPE html>",
                b"<HTML>",
                b"\n<svg>",
                b"<SCRIPT>",
                b"%PDF-disguised",
            ]
        )
    ]
    return [{"name": n, "filename": f, "media_type": t, "hex": b.hex()} for n, f, t, b in cases] + [
        {
            "name": "exact-limit",
            "filename": "report.txt",
            "media_type": "text/plain",
            "size": evidence__evidence_effects.FILE_LIMIT,
        },
        {
            "name": "over-limit",
            "filename": "report.txt",
            "media_type": "text/plain",
            "size": evidence__evidence_effects.FILE_LIMIT + 1,
        },
    ]


def _http_validate(filename: str, media_type: str, content: bytes) -> tuple[str, str]:
    with supplier_errors():
        return evidence__evidence_effects.validate_file(filename, media_type, content)


def validate_probe(case: dict[str, Any]) -> Any:
    content = b"x" * case["size"] if "size" in case else bytes.fromhex(case["hex"])
    try:
        return {"result": list(_http_validate(case["filename"], case["media_type"], content))}
    except Exception as error:
        return {
            "error": type(error).__name__,
            "status": getattr(error, "status_code", None),
            "detail": str(getattr(error, "detail", error)),
        }


def workflow_probe(mode: str) -> dict[str, Any]:
    with TemporaryDirectory(prefix="supplier-evidence-", dir="/var/tmp") as directory:
        database = None
        counter = 0

        def token(size: int) -> str:
            nonlocal counter
            counter += 1
            return f"{counter:0{size * 2}x}"

        try:
            with ExitStack() as stack:
                stack.enter_context(patch("time.time", return_value=NOW))
                stack.enter_context(patch("secrets.token_hex", side_effect=token))
                stack.enter_context(
                    patch(
                        "secrets.token_urlsafe", side_effect=lambda size: "synthetic-" + token(size)
                    )
                )
                stack.enter_context(patch.object(auth__passwords, "password_hash", synthetic_hash))
                stack.enter_context(
                    patch.object(auth__passwords, "password_matches", synthetic_matches)
                )
                settings, app, owner, other, portal, user, _ = build_setup(Path(directory))
                database = app.state.database
                responses: list[dict[str, Any]] = []
                calls: list[dict[str, Any]] = []

                def request(client: Any, method: str, url: str, **kwargs: Any) -> Any:
                    response = client.request(method, url, **kwargs)
                    try:
                        value = normalize(response.json())
                    except ValueError:
                        value = {
                            "hex": response.content.hex(),
                            "headers": {
                                key: response.headers[key]
                                for key in [
                                    "content-type",
                                    "content-disposition",
                                    "cache-control",
                                    "x-content-type-options",
                                    "content-security-policy",
                                ]
                                if key in response.headers
                            },
                        }
                    responses.append({"status": response.status_code, "body": value})
                    return value

                invitation = invite(owner)
                h = headers(invitation)
                rid = invitation["id"]
                if mode == "count-quota":
                    stack.enter_context(patch.object(api__evidence_effects, "FILE_COUNT_LIMIT", 0))
                if mode == "request-quota":
                    stack.enter_context(patch.object(api__evidence_effects, "REQUEST_LIMIT", 1))
                if mode == "tenant-quota":
                    stack.enter_context(patch.object(api__evidence_effects, "TENANT_LIMIT", 1))
                if mode == "bad-key":
                    settings.security_key = "bad"
                file = request(
                    portal,
                    "POST",
                    "/api/supplier-portal/evidence",
                    headers=h,
                    files={"file": ("annual.txt", b"Synthetic annual statement", "text/plain")},
                )
                worker: Any = None
                fid = file.get("id")
                if fid:
                    url = f"/api/supplier-portal/evidence/{fid}"
                    request(portal, "GET", url + "/download", headers=h)
                    with database.sessions() as session:
                        db__sessions.bind_tenant(session, user["workspace_id"])
                        row = session.get(db__models.SupplierEvidence, fid)
                        assert row is not None
                        if mode == "claimed":
                            row.claimed_until = NOW + 1
                        if mode == "max-attempts":
                            row.scan_attempts = 3
                        if mode == "invalid-token":
                            row.ciphertext = b"invalid"
                        if mode == "wrong-size":
                            row.size_bytes += 1
                        if mode == "wrong-hash":
                            row.sha256 = "0" * 64
                        session.commit()

                    def run(args: list[str], **kwargs: Any) -> Any:
                        path = Path(args[-1])
                        calls.append(
                            {
                                "args": [
                                    Path(args[0]).name,
                                    *args[1:-1],
                                    "<private-file>" + path.suffix,
                                ],
                                "filename_chars": len(path.stem),
                                "prefix": path.parent.name.startswith("openscope-evidence-"),
                                "mode": stat.S_IMODE(path.stat().st_mode),
                                "content": path.read_bytes().hex(),
                                "stdin": kwargs["stdin"],
                                "stdout": kwargs["stdout"],
                                "stderr": kwargs["stderr"],
                                "timeout": kwargs["timeout"],
                                "check": kwargs["check"],
                            }
                        )
                        if mode == "timeout":
                            raise subprocess.TimeoutExpired("synthetic-scanner", 45)
                        if mode == "oserror":
                            raise OSError("synthetic failure")
                        return subprocess.CompletedProcess(
                            args, {"infected": 1, "scanner-error": 2}.get(mode, 0)
                        )

                    stack.enter_context(
                        patch.object(vars(scanner_adapter)["subprocess"], "run", side_effect=run)
                    )
                    worker = evidence__scanning.scan_evidence(
                        database, settings, user["workspace_id"]
                    )
                    if mode == "retry":
                        worker = [
                            worker,
                            evidence__scanning.scan_evidence(
                                database, settings, user["workspace_id"]
                            ),
                        ]
                    request(portal, "GET", url + "/download", headers=h)
                    request(owner, "GET", f"/api/supplier-requests/{rid}/evidence/{fid}/download")
                    request(other, "GET", f"/api/supplier-requests/{rid}/evidence/{fid}/download")
                    if mode == "withdraw":
                        request(portal, "POST", url + "/withdraw", headers=h)
                        request(portal, "POST", url + "/withdraw", headers=h)
                    request(owner, "GET", f"/api/supplier-requests/{rid}/evidence")
                request(owner, "GET", f"/api/supplier-requests/{rid}/history")
                saved = {}
                with database.engine.connect() as connection:
                    for model in [
                        db__models.SupplierRequest,
                        db__models.SupplierEvidence,
                        db__models.SupplierQuota,
                        db__models.SupplierEvent,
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
                                # Random ciphertext is opaque; downloads separately verify content.
                                row["ciphertext"] = bool(row["ciphertext"])
                        saved[model.__name__] = normalize(rows)
                return {
                    "responses": responses,
                    "worker": worker,
                    "calls": calls,
                    "persisted": saved,
                }
        finally:
            if database is not None:
                database.engine.dispose()
            release_application_test_resources()


WORKFLOWS = [
    "clean",
    "infected",
    "scanner-error",
    "timeout",
    "oserror",
    "invalid-token",
    "wrong-size",
    "wrong-hash",
    "claimed",
    "max-attempts",
    "withdraw",
    "count-quota",
    "request-quota",
    "tenant-quota",
    "bad-key",
    "retry",
]
