"""Native file and scanner adapters: no HTTP, database or real antivirus service."""

import hashlib
import stat
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest
from cryptography.fernet import Fernet

from openscope.infrastructure.files import supplier_evidence as files
from openscope.infrastructure.files import supplier_scanner as scanner
from openscope.suppliers.application.models import SupplierFailure, SupplierFailureKind


@pytest.mark.parametrize(
    ("filename", "media", "data"),
    [
        ("report.txt", "text/plain", b"Annual\n\tstatement"),
        ("REPORT.TXT", "text/plain", b"\xef\xbb\xbfAnnual"),
        ("تقرير.pdf", "application/pdf", b"%PDF-1.4\nstatement\n%%EOF"),
    ],
)
def test_native_validation_returns_original_name_and_type(
    filename: str, media: str, data: bytes
) -> None:
    assert files.validate_file(filename, media, data) == (filename, media)


@pytest.mark.parametrize(
    ("filename", "media", "data", "kind"),
    [
        ("../report.txt", "text/plain", b"annual", SupplierFailureKind.INVALID),
        ("report.txt", "text/plain", b"\xff", SupplierFailureKind.INVALID),
        ("report.txt", "text/plain", b"<html>", SupplierFailureKind.INVALID),
        ("report.pdf", "application/pdf", b"not-pdf", SupplierFailureKind.INVALID),
        ("report.txt", "text/plain", b"", SupplierFailureKind.TOO_LARGE),
        ("report.html", "text/html", b"text", SupplierFailureKind.UNSUPPORTED),
    ],
)
def test_native_validation_failures_are_not_http(
    filename: str, media: str, data: bytes, kind: SupplierFailureKind
) -> None:
    with pytest.raises(SupplierFailure) as error:
        files.validate_file(filename, media, data)
    assert error.value.kind is kind


def test_read_limit_is_live_and_size_guard_precedes_name_type_validation() -> None:
    with pytest.raises(SupplierFailure) as error:
        files.validate_file("../bad.exe", "executable", b"abcd", file_limit=3)
    assert error.value.kind is SupplierFailureKind.TOO_LARGE
    assert files.validate_file("r.txt", "text/plain", b"abc", file_limit=3) == (
        "r.txt",
        "text/plain",
    )


@pytest.mark.parametrize("mode", ["valid", "token", "size", "hash", "unexpected"])
def test_native_authenticated_decryption_and_integrity_fences(mode: str) -> None:
    cipher = Fernet(Fernet.generate_key())
    row = SimpleNamespace(
        ciphertext=cipher.encrypt(b"annual"),
        size_bytes=6,
        sha256=hashlib.sha256(b"annual").hexdigest(),
    )
    factory = Mock(return_value=cipher)
    if mode == "token":
        row.ciphertext = b"invalid"
    if mode == "size":
        row.size_bytes += 1
    if mode == "hash":
        row.sha256 = "0" * 64
    if mode == "unexpected":
        factory.side_effect = RuntimeError("unexpected")
    if mode == "valid":
        assert files.decrypt_file(row, cipher_factory=factory) == b"annual"
    elif mode == "unexpected":
        with pytest.raises(RuntimeError, match="unexpected"):
            files.decrypt_file(row, cipher_factory=factory)
    else:
        with pytest.raises(SupplierFailure) as error:
            files.decrypt_file(row, cipher_factory=factory)
        assert error.value.kind is (
            SupplierFailureKind.UNAVAILABLE if mode == "token" else SupplierFailureKind.CONFLICT
        )
    factory.assert_called_once_with()


@pytest.mark.parametrize("value", [None, "relative-clamscan", "/missing/scanner"])
def test_scanner_rejects_invalid_configuration_before_io(value: str | None) -> None:
    with pytest.raises(ValueError, match="absolute executable"):
        scanner.configured_scanner(value)


def test_scanner_reads_current_executable_permissions(tmp_path: Path) -> None:
    path = tmp_path / "scanner"
    path.write_text("synthetic")
    path.chmod(0o600)
    with pytest.raises(ValueError):
        scanner.configured_scanner(str(path))
    path.chmod(0o700)
    assert scanner.configured_scanner(str(path)) == path


@pytest.mark.parametrize(
    ("code", "expected"), [(0, "clean"), (1, "rejected"), (2, "scan_error"), (-9, "scan_error")]
)
def test_scanner_uses_exclusive_private_file_no_shell_and_suppressed_streams(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int, expected: str
) -> None:
    seen: list[Path] = []

    def run(args: list[str], **kwargs: Any) -> Any:
        path = Path(args[-1])
        seen.append(path)
        assert args[:-1] == [str(tmp_path / "scanner"), "--no-summary", "--"]
        assert path.suffix == ".pdf" and len(path.stem) == 32
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
        assert path.read_bytes() == b"private plaintext"
        assert kwargs == {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "timeout": 45,
            "check": False,
        }
        return subprocess.CompletedProcess(args, code)

    monkeypatch.setattr(subprocess, "run", run)
    assert (
        scanner.scan(tmp_path / "scanner", "hostile name.PDF".lower(), b"private plaintext")
        == expected
    )
    assert len(seen) == 1 and not seen[0].exists() and not seen[0].parent.exists()


@pytest.mark.parametrize(
    "failure", [OSError("io"), subprocess.TimeoutExpired("scanner", 45), RuntimeError("unexpected")]
)
def test_scanner_cleans_temporary_plaintext_and_propagates_to_original_worker_boundary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: Exception
) -> None:
    seen = []

    def run(*args: Any, **kwargs: Any) -> Any:
        seen.append(Path(args[0][-1]))
        raise failure

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(type(failure)) as error:
        scanner.scan(tmp_path / "scanner", "r.txt", b"secret")
    assert error.value is failure and not seen[0].exists() and not seen[0].parent.exists()
