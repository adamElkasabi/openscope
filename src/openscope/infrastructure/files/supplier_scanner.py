"""Concrete ClamAV-compatible private-file invocation; no lease, SQL or audit ownership."""

import os
import secrets
import subprocess
import tempfile
from pathlib import Path


def configured_scanner(value: str | None) -> Path:
    """Validate the current absolute executable before a worker claims any evidence."""
    scanner = Path(value or "")
    if not scanner.is_absolute() or not scanner.is_file() or not os.access(scanner, os.X_OK):
        raise ValueError("Configure an absolute executable OPENSCOPE_EVIDENCE_SCANNER (clamscan)")
    return scanner


def scan(scanner: Path, filename: str, content: bytes) -> str:
    """Use an exclusive 0600 file, suppressed process streams and the existing timeout.

    Errors propagate to the worker's original fail-closed boundary. Temporary files
    are cleaned on normal completion and exceptional exit; no shell or URL fetching.
    """
    with tempfile.TemporaryDirectory(prefix="openscope-evidence-") as directory:
        path = Path(directory) / (secrets.token_hex(16) + Path(filename).suffix)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 384)
        with os.fdopen(fd, "wb") as output:
            output.write(content)
        result = subprocess.run(
            [str(scanner), "--no-summary", "--", str(path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=45,
            check=False,
        )
    return {0: "clean", 1: "rejected"}.get(result.returncode, "scan_error")
