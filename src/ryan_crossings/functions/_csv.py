"""Stream machine and analyst CSVs with the same schema and publication rules."""

import csv
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from ryan_core.functions.csv_safety import safe_cell


@contextmanager
def report_rows(
    target: Path, fields: Sequence[str], *, spreadsheet_safe: bool
) -> Generator[Callable[[Mapping[str, object]], None], None, None]:
    """Replace a report only after all rows are encoded and the stream is closed."""
    with TemporaryDirectory(dir=target.parent, prefix=".crossings-") as temporary:
        staged = Path(temporary) / "report.csv"
        with staged.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()

            def write(row: Mapping[str, object]) -> None:
                writer.writerow({key: safe_cell(value) for key, value in row.items()} if spreadsheet_safe else row)

            yield write
        staged.replace(target)
