"""Real file-adapter error/encoding checks; no policy or provider mocks."""

import csv
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from openscope.classify.domain.memory import SupplierMemory
from openscope.classify.domain.models import ClassifiedLine
from openscope.infrastructure.files.classification_memory import (
    load_supplier_memory,
    save_supplier_memory,
)
from openscope.infrastructure.files.classification_review import read_review_csv, write_review_csv
from openscope.shared.errors import OpenScopeError


def test_memory_missing_corrupt_and_invalid_files_stay_distinct(tmp_path: Path) -> None:
    path = tmp_path / "memory.json"
    assert len(load_supplier_memory(path)) == 0
    path.write_text("invalid json")
    with pytest.raises(json.JSONDecodeError):
        load_supplier_memory(path)
    path.write_text('{"acme": {"decision": "exclude"}}')
    with pytest.raises(ValidationError):
        load_supplier_memory(path)
    with pytest.raises(FileNotFoundError):
        save_supplier_memory(SupplierMemory(), tmp_path / "absent" / "memory.json")


def test_review_csv_bom_trimmed_edits_and_invalid_row_origin(tmp_path: Path) -> None:
    path = tmp_path / "review.csv"
    row = ClassifiedLine.model_validate(
        {
            "line": {"line_id": "A", "amount": 10, "currency": "EUR", "supplier": "Café"},
            "classification": {"decision": "unsure", "confidence": 0, "source": "none"},
            "status": "needs_review",
        }
    )
    write_review_csv([row], path)
    with path.open(newline="") as source:
        reader = csv.DictReader(source)
        columns = reader.fieldnames
        records = list(reader)
    assert columns is not None
    records[0]["review_action"] = "  exclude  "
    with path.open("w", newline="", encoding="utf-8-sig") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)
    loaded, edit = read_review_csv(path)[0]
    assert loaded.line.supplier == "Café"
    assert edit["review_action"] == "exclude"
    records[0]["amount"] = "invalid"
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=columns)
        writer.writeheader()
        writer.writerows(records)
    with pytest.raises(OpenScopeError) as caught:
        read_review_csv(path)
    assert str(caught.value).startswith(f"{path}:2: invalid review row:")
