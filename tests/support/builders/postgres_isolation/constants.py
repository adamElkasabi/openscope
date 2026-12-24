from __future__ import annotations

import os

import pytest

OWNER = os.environ.get("OPENSCOPE_TEST_POSTGRES_OWNER")
pytestmark = pytest.mark.skipif(not OWNER, reason="Isolated PostgreSQL test server not configured")
