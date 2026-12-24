from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from openscope.infrastructure.files import workspace_uploads


@pytest.mark.parametrize("failed", [True, False])
def test_temporary_upload_cleanup_retains_original_finally_on_parse_result_or_failure(
    failed: bool,
) -> None:
    with TemporaryDirectory(dir="/var/tmp") as folder:
        path = Path(folder) / "synthetic.csv"

        def save(value: bytes) -> Path:
            path.write_bytes(value)
            return path

        def read(value: Path) -> bytes:
            assert value.read_bytes() == b"synthetic"
            if failed:
                raise RuntimeError("synthetic")
            return b"parsed"

        if failed:
            with pytest.raises(RuntimeError, match="synthetic"):
                workspace_uploads.read_csv(b"synthetic", save=save, read=read)
        else:
            assert workspace_uploads.read_csv(b"synthetic", save=save, read=read) == b"parsed"
        assert not path.exists()
