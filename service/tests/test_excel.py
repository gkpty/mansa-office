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


def test_csv_reads_like_a_sheet() -> None:
    from mansa_agents.files.excel import csv_to_text
    from mansa_agents.purchasing.intake import file_content, file_kind

    data = b"item,qty,price\nShibuya,4,215.30\n\n"
    assert file_kind("PMA consumption.CSV") == "csv"
    assert file_content("csv", data) == csv_to_text(data)
    assert csv_to_text(data) == "row\tcells…\n1\titem\tqty\tprice\n2\tShibuya\t4\t215,30".replace(
        ",30", ".30"
    )


def test_csv_with_semicolons_and_other_encodings() -> None:
    from mansa_agents.files.excel import csv_to_text

    european = "artikel;mängd;pris\nELMONORDIC 44036;9,5;73\n".encode("cp1252")
    assert "2\tELMONORDIC 44036\t9,5\t73" in csv_to_text(european)
    assert "mängd" in csv_to_text(european)
    chinese = "品名,数量,单位\n6032-1#,20.1,米\n".encode("gbk")
    assert "2\t6032-1#\t20.1\t米" in csv_to_text(chinese)
    with_bom = "﻿sku,amount\nhrnn-crml,1.1\n".encode()
    assert csv_to_text(with_bom).startswith("row\tcells…\n1\tsku\tamount")


def test_an_empty_or_binary_csv_is_refused() -> None:
    import pytest

    from mansa_agents.files.excel import csv_to_text

    with pytest.raises(ValueError, match="empty"):
        csv_to_text(b"\n,,\n")
    with pytest.raises(ValueError, match="not a text CSV"):
        csv_to_text(b"PK\x03\x04\x00\x00binary")
