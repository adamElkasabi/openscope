"""Execute the real CI evidence guard against isolated Git indexes."""

import subprocess
import textwrap
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[3]
_WORKFLOW = _ROOT / ".github/workflows/ci.yml"


def _guard() -> str:
    lines = _WORKFLOW.read_text().splitlines()
    start = lines.index("      - name: Generated evidence is not source")
    assert lines[start + 1] == "        run: |"
    body: list[str] = []
    for line in lines[start + 2 :]:
        if line and not line.startswith("          "):
            break
        body.append(line)
    return textwrap.dedent("\n".join(body))


def _run_guard(repo: Path, paths: list[str]) -> subprocess.CompletedProcess[str]:
    subprocess.run(["git", "init", "--quiet", str(repo)], check=True)
    for path in paths:
        file = repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("Synthetic fixture, not a real verification report.\n")
    if paths:
        subprocess.run(["git", "-C", str(repo), "add", "--", *paths], check=True)
    return subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", _guard()],
        cwd=repo,
        capture_output=True,
        text=True,
    )


@pytest.mark.parametrize(
    "path",
    [
        "docs/refactoring/evidence/nested/backend.log",
        "docs/refactoring/evidence/nested/pytest.xml",
        "docs/refactoring/evidence/nested/verification.json",
        "docs/refactoring/evidence/report with spaces.log",
        "docs/refactoring/baseline-repair-verification.json",
        "docs/XBRL_VALIDATION.json",
        "docs/audit/test_results.json",
        "docs/audit/nested/run.json",
    ],
)
def test_ci_guard_rejects_and_names_tracked_generated_output(tmp_path: Path, path: str) -> None:
    result = _run_guard(tmp_path, [path, "docs/audit/factor_manifest.json"])
    assert result.returncode == 1
    assert "::error::Generated verification reports are tracked." in result.stdout
    assert path in result.stdout
    assert "docs/audit/factor_manifest.json" not in result.stdout


@pytest.mark.parametrize(
    "paths",
    [
        [],
        ["docs/audit/factor_manifest.json"],
        ["docs/audit/AUDIT.md", "docs/refactoring/EVIDENCE_POLICY.md"],
        ["tests/reference/financial_cases.json"],
        ["tests/integration/contracts/fixtures/pcaf-before-3.13.json.gz"],
        ["src/openscope/pcaf_templates.json"],
    ],
)
def test_ci_guard_preserves_authoritative_references(tmp_path: Path, paths: list[str]) -> None:
    result = _run_guard(tmp_path, paths)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Evidence policy passed" in result.stdout


def test_ci_guard_does_not_reject_untracked_local_reports(tmp_path: Path) -> None:
    file = tmp_path / "docs/refactoring/evidence/local.log"
    file.parent.mkdir(parents=True)
    file.write_text("Local only.\n")
    result = _run_guard(tmp_path, ["docs/audit/factor_manifest.json"])
    assert result.returncode == 0, result.stdout + result.stderr


def test_ci_guard_precedes_dependency_installation_and_fails_closed(tmp_path: Path) -> None:
    workflow = _WORKFLOW.read_text()
    assert (
        workflow.index("uses: actions/checkout@")
        < workflow.index("name: Generated evidence is not source")
        < workflow.index("pip install")
    )
    # Not being in a Git checkout must not be mistaken for an empty tracked index.
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", _guard()],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Evidence policy passed" not in result.stdout


def test_versioned_pcaf_package_has_no_superseded_same_name_module() -> None:
    assert (_ROOT / "src/openscope/pcaf/__init__.py").is_file()
    assert not (_ROOT / "src/openscope/pcaf.py").exists()
