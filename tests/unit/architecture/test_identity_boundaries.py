"""Identity policy owns no HTTP/ORM/crypto implementation or ambient clock/network I/O."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

_ALLOWED = {
    "__future__",
    "hashlib",
    "hmac",
    "collections.abc",
    "dataclasses",
    "typing",
    "urllib.parse",
    "openscope.identity.domain.models",
    "openscope.identity.domain.ports",
}


def check(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _ALLOWED
        elif isinstance(node, ast.Import):
            assert all(alias.name in _ALLOWED for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_identity_has_only_the_approved_policy_owners() -> None:
    spec = importlib.util.find_spec("openscope.identity")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    assert {str(p.relative_to(root)) for p in root.rglob("*.py")} == {
        "__init__.py",
        "domain/__init__.py",
        "domain/models.py",
        "domain/ports.py",
        "domain/policies.py",
        "application/__init__.py",
        "application/commands.py",
        "application/models.py",
        "application/ports.py",
        "application/common.py",
        "application/sessions.py",
        "application/enrollment.py",
        "application/recovery.py",
        "application/provisioning.py",
    }
    for path in (root / "domain").rglob("*.py"):
        check(path.read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from openscope.api.auth import password_hash",
        "from openscope.api.settings import Settings",
        "from openscope.api.db import User",
        "from fastapi import HTTPException",
        "import sqlalchemy",
        "import pyotp",
        "from cryptography.fernet import Fernet",
        "import time",
        "import secrets",
        "import smtplib",
        "import socket",
        "import os",
        "from pathlib import Path",
        "import json",
        "from openscope.infrastructure.system import clock",
        "from .models import RateWindow",
        "open('secret')",
        "__import__('socket')",
        "eval('1')",
        "exec('pass')",
    ],
)
def test_policy_guard_rejects_adapters_ambient_time_and_io(source: str) -> None:
    with pytest.raises(AssertionError):
        check(source)


@pytest.mark.parametrize(
    "module",
    [
        "openscope.identity",
        "openscope.identity.domain.models",
        "openscope.identity.domain.ports",
        "openscope.identity.domain.policies",
    ],
)
def test_cold_policy_import_does_not_load_its_adapters(module: str) -> None:
    code = f"""
import importlib, sys
importlib.import_module({module!r})
assert not any(name in sys.modules for name in (
    'fastapi', 'sqlalchemy', 'pyotp', 'cryptography', 'smtplib', 'openscope.api.auth',
    'openscope.api.identity_security', 'openscope.api.settings', 'openscope.api.db',
))
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_api_delegates_instead_of_copying_the_extracted_rules() -> None:
    from openscope.api import identity_security
    from openscope.identity.domain import policies

    assert identity_security.digest is policies.digest
    for module, functions in {
        "openscope.interfaces.api.schemas.identity": {"normalize_email"},
        "openscope.api.identity_security": {
            "action_expiry",
            "action_mail",
            "require_mail_configuration",
        },
        "openscope.infrastructure.persistence.sqlalchemy.identity_security": {
            "rate_window",
            "action_unavailable",
        },
        "openscope.infrastructure.security.totp": {"matching_totp_step", "consume_recovery_code"},
    }.items():
        spec = importlib.util.find_spec(module)
        assert spec is not None and spec.origin is not None
        tree = ast.parse(Path(spec.origin).read_text())
        calls = {
            n.func.id
            for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
        }
        assert functions <= calls
        assert not functions & {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


_APP_ALLOWED = {
    "__future__",
    "contextlib",
    "dataclasses",
    "enum",
    "typing",
    "openscope.identity.application",
    "openscope.identity.application.commands",
    "openscope.identity.application.ports",
    "openscope.identity.application.models",
    "openscope.identity.application.common",
    "openscope.identity.domain.policies",
    "openscope.identity.domain.ports",
}


def check_application(source: str) -> None:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom):
            assert not node.level and node.module in _APP_ALLOWED
        elif isinstance(node, ast.Import):
            assert all(alias.name in _APP_ALLOWED for alias in node.names)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"open", "__import__", "eval", "exec"}


def test_identity_application_has_no_api_persistence_or_concrete_crypto_dependency() -> None:
    spec = importlib.util.find_spec("openscope.identity.application")
    assert spec is not None and spec.submodule_search_locations is not None
    root = Path(next(iter(spec.submodule_search_locations)))
    for path in root.rglob("*.py"):
        check_application(path.read_text())


@pytest.mark.parametrize(
    "source",
    [
        "from fastapi import HTTPException",
        "from sqlalchemy.orm import Session",
        "from openscope.api import db",
        "from openscope.api.settings import Settings",
        "from openscope.api.auth import Credentials",
        "from openscope.api import identity_security",
        "import pyotp",
        "import secrets",
        "import time",
        "import smtplib",
        "from cryptography.fernet import Fernet",
        "from openscope.infrastructure.mail import smtp",
        "from pathlib import Path",
        "from .ports import Store",
        "open('secret')",
    ],
)
def test_application_guard_rejects_adapter_and_ambient_dependencies(source: str) -> None:
    with pytest.raises(AssertionError):
        check_application(source)


@pytest.mark.parametrize(
    "module",
    [
        "__init__",
        "commands",
        "ports",
        "models",
        "common",
        "sessions",
        "enrollment",
        "recovery",
        "provisioning",
    ],
)
def test_cold_application_import_loads_no_legacy_adapter(module: str) -> None:
    name = "openscope.identity.application" + ("." + module if module != "__init__" else "")
    code = f"""
import importlib, sys
importlib.import_module({name!r})
assert not any(n in sys.modules for n in (
    'fastapi', 'sqlalchemy', 'pyotp', 'cryptography', 'smtplib', 'openscope.api.auth',
    'openscope.api.identity_security', 'openscope.api.identity_store', 'openscope.api.settings',
))
"""
    result = subprocess.run([sys.executable, "-c", code], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def test_auth_router_has_no_sql_queries_mutation_or_transaction_implementation() -> None:
    spec = importlib.util.find_spec("openscope.api.auth")
    assert spec is not None and spec.origin is not None
    tree = ast.parse(Path(spec.origin).read_text())
    router = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "router")
    for node in ast.walk(ast.Module(body=router.body, type_ignores=[])):
        if isinstance(node, ast.Name):
            assert node.id not in {
                "db",
                "select",
                "IntegrityError",
                "Session",
                "pyotp",
                "secrets",
                "time",
            }
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr not in {
                "add",
                "commit",
                "flush",
                "rollback",
                "scalar",
                "scalars",
                "delete",
            }
