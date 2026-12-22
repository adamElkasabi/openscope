"""Existing source/metadata JSON formatting and in-memory ZIP evidence adapter."""

import io
import json
import zipfile
from collections.abc import Mapping

from openscope.reporting.domain.models import Disclosure


class JsonZipEvidence:
    """Encode the two existing JSON policies and archive payloads in supplied order."""

    def source(self, report: Disclosure) -> str:
        """Serialize source disclosure with the original strict finite JSON policy."""
        return json.dumps(report.as_dict(), indent=2, allow_nan=False)

    def metadata(self, value: Mapping[str, object]) -> str:
        """Serialize coverage/validation/catalog using the existing JSON formatting."""
        return json.dumps(value, indent=2)

    def archive(self, payloads: Mapping[str, str]) -> bytes:
        """Write the five existing evidence members with the original ZIP compression."""
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, text in payloads.items():
                archive.writestr(name, text)
        return output.getvalue()
