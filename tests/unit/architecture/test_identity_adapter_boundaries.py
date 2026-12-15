"""Concrete security/SMTP owners cannot acquire HTTP, ORM, API or file-I/O dependencies."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_MODULES = [
    "openscope.infrastructure.security.passwords",
    "openscope.infrastructure.security.identity_secrets",
    "openscope.infrastructure.security.totp",
    "openscope.infrastructure.mail.smtp",
]
_ALLOWED = {
    "__future__",
    "hashlib",
    "hmac",
    "secrets",
    "time",
    "collections.abc",
    "typing",
    "cryptography.fernet",
    "pyotp",
    "smtplib",
    "ssl",
    "email.message",
    "openscope.identity.application.models",
    "openscope.identity.application.ports",
    "openscope.identity.domain.policies",
    "openscope.identity.domain.ports",
}


def check_adapter(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        elif isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


@pytest.mark.parametrize("module", _MODULES)
def test_concrete_adapter_has_only_consumed_inward_dependencies(module: str) -> None:
    spec = importlib.util.find_spec(module)
    assert spec is not None and spec.origin is not None
    check_adapter(Path(spec.origin).read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api import db",
        "from openscope.api.settings import Settings",
        "from openscope.api.identity_security import decrypt",
        "import fastapi",
        "from sqlalchemy import select",
        "from pathlib import Path",
        "import requests",
        "from .totp import new_secret",
        "open('secret')",
        "__import__('socket')",
    ],
)
def test_adapter_guard_rejects_api_persistence_and_unrelated_io(source: str) -> None:
    with pytest.raises(AssertionError):
        check_adapter(source)


@pytest.mark.parametrize("module", _MODULES)
def test_cold_concrete_import_never_loads_api_http_or_orm(module: str) -> None:
    code = f"""
import importlib,sys
importlib.import_module({module!r})
assert not any(n == 'openscope.api' or n.startswith('openscope.api.') for n in sys.modules)
assert not any(n in sys.modules for n in ['fastapi','sqlalchemy'])
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_legacy_entries_delegate_instead_of_retaining_concrete_algorithms() -> None:
    required = {
        "openscope.api.auth": {"passwords.password_hash", "passwords.password_matches"},
        "openscope.api.identity_security": {
            "identity_secrets.cipher",
            "identity_secrets.encrypt",
            "identity_secrets.decrypt",
            "totp.second_factor",
            "smtp.send",
        },
        "openscope.api.identity_composition": {"totp.new_secret", "totp.provisioning_uri"},
    }
    for module, delegated in required.items():
        spec = importlib.util.find_spec(module)
        assert spec is not None and spec.origin is not None
        tree = ast.parse(Path(spec.origin).read_text())
        calls = {ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
        assert delegated <= calls
        assert not calls & {
            "hashlib.pbkdf2_hmac",
            "hashlib.scrypt",
            "hmac.compare_digest",
            "Fernet",
            "pyotp.TOTP",
            "pyotp.random_base32",
            "smtplib.SMTP",
            "EmailMessage",
            "ssl.create_default_context",
        }
