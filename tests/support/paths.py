"""Repository paths resolved once at the test harness boundary, never from moved test depth."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
