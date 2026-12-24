"""Run existing pure units with an adapter-import audit, not additional test coverage.

Use PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 so unrelated globally installed pytest plugins
cannot import HTTP/database providers on behalf of this isolated acceptance gate.
The full single-process suite remains independently mandatory.
"""

import sys
from pathlib import Path

import pytest

_FORBIDDEN_ROOTS = {
    "fastapi",
    "sqlalchemy",
    "httpx",
    "requests",
    "smtplib",
    "cryptography",
    "anthropic",
}
_FORBIDDEN_PREFIXES = (
    "openscope.infrastructure",
    "openscope.interfaces",
    "openscope.bootstrap",
)


class UnitImportAudit:
    """Fail isolation if a unit or any transitive helper imports an adapter."""

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        """Audit imports after collection and execution without altering assertions."""
        forbidden = sorted(
            name
            for name in sys.modules
            if name.split(".")[0] in _FORBIDDEN_ROOTS
            or any(
                name == prefix or name.startswith(prefix + ".") for prefix in _FORBIDDEN_PREFIXES
            )
        )
        print("Pure unit forbidden imports:", forbidden)
        if forbidden:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


def main() -> int:
    """Run isolated units only when invoked as a command."""
    root = Path(__file__).resolve().parents[1]
    return int(pytest.main([str(root / "tests/unit")], plugins=[UnitImportAudit()]))


if __name__ == "__main__":
    raise SystemExit(main())
