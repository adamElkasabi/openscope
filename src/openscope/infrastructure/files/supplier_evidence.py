"""Concrete supplier evidence byte validation/decryption; no API, ORM or network."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from cryptography.fernet import InvalidToken

from openscope.suppliers.application.models import SupplierFailure, SupplierFailureKind


class ByteCipher(Protocol):
    """Consumed authenticated-byte cipher operation."""

    def decrypt(self, token: bytes) -> bytes:
        """Decrypt the existing authenticated token bytes."""
        ...


class EncryptedEvidence(Protocol):
    """Read-only integrity metadata; never a database dependency."""

    @property
    def ciphertext(self) -> bytes:
        """Read the stored authenticated token."""
        ...

    @property
    def size_bytes(self) -> int:
        """Read the original plaintext size."""
        ...

    @property
    def sha256(self) -> str:
        """Read the original plaintext digest."""
        ...


def validate_file(
    filename: str, media_type: str, content: bytes, *, file_limit: int = 5242880
) -> tuple[str, str]:
    """Validate the existing filename, declared type and byte/signature limits."""
    if not content or len(content) > file_limit:
        raise SupplierFailure(
            SupplierFailureKind.TOO_LARGE, "Evidence must contain 1 byte to 5 MiB"
        )
    if (
        not filename
        or len(filename) > 180
        or any(c in filename for c in '/\\<>:"|?*')
        or any(ord(c) < 32 or ord(c) == 127 for c in filename)
        or filename.startswith(".")
        or filename.endswith((".", " "))
    ):
        raise SupplierFailure(
            SupplierFailureKind.INVALID, "Use a simple filename without paths or control characters"
        )
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf" and media_type == "application/pdf":
        if not content.startswith(b"%PDF-") or b"%%EOF" not in content[-1024:]:
            raise SupplierFailure(
                SupplierFailureKind.INVALID, "PDF signature/end marker does not match"
            )
    elif suffix == ".txt" and media_type == "text/plain":
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise SupplierFailure(
                SupplierFailureKind.INVALID, "Text evidence must be UTF-8"
            ) from None
        if any(
            not c.isprintable() and c not in "\n\r\t" for c in text
        ) or text.lstrip().lower().startswith(("<!doctype", "<html", "<svg", "<script", "%pdf-")):
            raise SupplierFailure(
                SupplierFailureKind.INVALID,
                "Active markup, disguised PDF or binary content is not text evidence",
            )
    else:
        raise SupplierFailure(
            SupplierFailureKind.UNSUPPORTED,
            "Only PDF (.pdf/application/pdf) and UTF-8 text (.txt/text/plain) supported",
        )
    return (filename, media_type)


def decrypt_file(row: EncryptedEvidence, *, cipher_factory: Callable[[], ByteCipher]) -> bytes:
    """Decrypt authenticated bytes and retain the original size/hash integrity fence."""
    try:
        content = cipher_factory().decrypt(row.ciphertext)
    except InvalidToken:
        raise SupplierFailure(
            SupplierFailureKind.UNAVAILABLE, "Evidence cannot be decrypted"
        ) from None
    if len(content) != row.size_bytes or hashlib.sha256(content).hexdigest() != row.sha256:
        raise SupplierFailure(SupplierFailureKind.CONFLICT, "Evidence integrity check failed")
    return content
