"""Write the API's OpenAPI spec to a file (used to generate the Angular client types)."""

import json
import sys
import tempfile
from pathlib import Path

from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.app import create_app

out = Path(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
with tempfile.TemporaryDirectory() as d:
    app = create_app(Settings(auth_enabled=False, db_url=f"sqlite:///{d}/spec.db"))
    try:
        spec = app.openapi()
    finally:
        app.state.database.close()
out.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
print(f"wrote {out}")
