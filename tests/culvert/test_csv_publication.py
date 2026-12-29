"""Crossings CSV mode and failure contracts."""

import csv
from pathlib import Path

import pytest

from ryan_crossings.functions._csv import report_rows


@pytest.mark.parametrize("safe", [True, False])
def test_csv_output_modes(tmp_path: Path, *, safe: bool) -> None:
    target = tmp_path / "rows.csv"
    target.write_bytes(b"old")
    with report_rows(target, ["name", "elevation"], spreadsheet_safe=safe) as write:
        write({"name": " =test", "elevation": -2.5})
        assert target.read_bytes() == b"old"
    assert list(csv.reader(target.read_text(encoding="utf-8").splitlines())) == [
        ["name", "elevation"],
        ["' =test" if safe else " =test", "-2.5"],
    ]


def test_failed_export_leaves_no_partial_file(tmp_path: Path) -> None:
    target = tmp_path / "rows.csv"
    target.write_bytes(b"old")

    def fail_after_first_row() -> None:
        with report_rows(target, ["name"], spreadsheet_safe=True) as write:
            write({"name": "one"})
            write({"other": "invalid"})

    with pytest.raises(ValueError, match="fields"):
        fail_after_first_row()
    assert target.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [target]
