"""Excel files are parsed here, in code: the Claude API does not take .xlsx documents.

Each sheet becomes a tab-separated table with its row numbers, so Claude can
map columns and point back at the exact rows it read.
"""

from __future__ import annotations

import csv
import io
import unicodedata
from datetime import date, datetime
from io import BytesIO
from typing import Any

import charset_normalizer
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


# Where Mansa's suppliers are: China, Taiwan, Vietnam, Europe; and UTF-16 exports.
CSV_ENCODINGS = ("gb18030", "big5", "cp1258", "cp1252", "utf_16")


def decode_csv(data: bytes) -> str:
    """UTF-8 when it is (with or without a byte-order mark); otherwise the encoding
    the bytes look like: GBK from a Chinese supplier, Windows-1252 from a European
    one. Plain decoding attempts can't tell those two apart."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        best = charset_normalizer.from_bytes(data, cp_isolation=list(CSV_ENCODINGS)).best()
        text = data.decode("cp1252", errors="replace") if best is None else str(best)
    # Windows-1258 (Vietnamese) keeps accents as separate marks: join them up.
    return unicodedata.normalize("NFC", text)


def csv_to_text(data: bytes, *, max_rows: int = 2000) -> str:
    """A CSV file as the same row-numbered, tab-separated text as a workbook sheet."""
    text = decode_csv(data)
    if "\x00" in text:
        raise ValueError("That file is not a text CSV.")
    sample = text[:20000]
    try:
        dialect: type[csv.Dialect] | csv.Dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows: list[str] = []
    for index, row in enumerate(csv.reader(io.StringIO(text), dialect), start=1):
        cells = [c.replace("\t", " ").replace("\n", " ").strip() for c in row]
        while cells and not cells[-1]:
            cells.pop()
        if not cells:
            continue
        if len(rows) >= max_rows:
            raise ValueError(f"The CSV has more than {max_rows} rows; split the file.")
        rows.append(f"{index}\t" + "\t".join(cells))
    if not rows:
        raise ValueError("The CSV file is empty.")
    return "row\tcells…\n" + "\n".join(rows)
