"""Existing versioned PBKDF2 encoder and historical scrypt verifier, unchanged formats."""

import hashlib
import hmac
import secrets
from collections.abc import Callable


def password_hash(password: str, salt: str | None = None) -> str:
    """PBKDF2-HMAC-SHA256 at 600,000 iterations; explicit versioned encoding."""
    salt = salt or secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 600000)
    return f"pbkdf2-sha256$600000${salt}${key.hex()}"


def password_matches(
    password: str, encoded: str, *, hash_password: Callable[[str, str | None], str] = password_hash
) -> bool:
    """Verify current PBKDF2 or historical scrypt encodings with constant-time comparison."""
    try:
        parts = encoded.split("$")
        if len(parts) == 4 and parts[:2] == ["pbkdf2-sha256", "600000"]:
            candidate = hash_password(password, parts[2])
        elif len(parts) == 3 and parts[0] == "scrypt":
            # Read historical hashes; successful login upgrades to the current KDF.
            key = hashlib.scrypt(password.encode(), salt=parts[1].encode(), n=16384, r=8, p=1)
            candidate = f"scrypt${parts[1]}${key.hex()}"
        else:
            return False
        return hmac.compare_digest(candidate, encoded)
    except (IndexError, ValueError):
        return False


DUMMY_HASH = password_hash("dummy-password", "0" * 32)
