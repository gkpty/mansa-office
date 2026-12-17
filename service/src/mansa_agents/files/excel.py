"""Excel files are parsed here, in code: the Claude API does not take .xlsx documents.

Each sheet becomes a tab-separated table with its row numbers, so Claude can
map columns and point back at the exact rows it read.
"""

from __future__ import annotations

from datetime import date, datetime
from io import BytesIO
from typing import Any

from openpyxl import load_workbook


def _cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime | date):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).replace("\t", " ").replace("\n", " ").strip()


def workbook_to_text(data: bytes, *, max_rows_per_sheet: int = 2000) -> str:
    """Every sheet as text, values only (formulas resolved to their cached results)."""
    workbook = load_workbook(BytesIO(data), read_only=True, data_only=True)
    parts: list[str] = []
    for sheet in workbook.worksheets:
        rows: list[str] = []
        for index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = [_cell(v) for v in row]
            while cells and not cells[-1]:
                cells.pop()
            if not cells:
                continue
            if len(rows) >= max_rows_per_sheet:
                raise ValueError(
                    f"Sheet {sheet.title!r} has more than {max_rows_per_sheet} rows; split the file."
                )
            rows.append(f"{index}\t" + "\t".join(cells))
        if rows:
            parts.append(f"## Sheet: {sheet.title}\nrow\tcells…\n" + "\n".join(rows))
    workbook.close()
    if not parts:
        raise ValueError("The workbook has no data.")
    return "\n\n".join(parts)
