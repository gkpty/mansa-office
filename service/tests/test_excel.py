from io import BytesIO

import pytest
from openpyxl import Workbook

from mansa_agents.files.excel import workbook_to_text


def workbook_bytes(rows: list[list[object]]) -> bytes:
    book = Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.title = "PO"
    for row in rows:
        sheet.append(row)
    out = BytesIO()
    book.save(out)
    return out.getvalue()


def test_rows_keep_their_numbers_and_skip_blank_rows() -> None:
    data = workbook_bytes(
        [["Item No.", "Description", "Qty", "Price"], [], ["007-AB", "Ciso bed", 4, 310.0]]
    )
    text = workbook_to_text(data)
    assert "## Sheet: PO" in text
    assert "1\tItem No.\tDescription\tQty\tPrice" in text
    assert "3\t007-AB\tCiso bed\t4\t310" in text
    assert "\n2\t" not in text


def test_empty_workbook_is_rejected() -> None:
    with pytest.raises(ValueError):
        workbook_to_text(workbook_bytes([]))
