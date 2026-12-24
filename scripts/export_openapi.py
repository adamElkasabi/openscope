"""Write the API's OpenAPI spec to a file (used to generate the Angular client types)."""

import argparse
import json
import tempfile
from pathlib import Path

from openscope.infrastructure.system.settings import Settings
from openscope.interfaces.api.app import create_app


def main() -> None:
    """Export a deterministic schema while closing the temporary database owner."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=Path("openapi.json"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        app = create_app(Settings(auth_enabled=False, db_url=f"sqlite:///{directory}/spec.db"))
        try:
            spec = app.openapi()
        finally:
            app.state.database.close()
    args.output.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
