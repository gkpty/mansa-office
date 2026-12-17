"""The Mansa Purchasing spreadsheet: its products, kit boxes and suppliers, and writing fixes."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from .catalog import CatalogProduct, KitPart, parts_from_rows, products_from_rows
from .sheet_check import Fix, SheetRow, rows_from_values

PRODUCTS_TAB = "products"
MULTIBOX_TAB = "multibox products"
SUPPLIERS_TAB = "suppliers"


class Sheets(Protocol):
    async def get_ranges(self, sheet_id: str, ranges: list[str]) -> list[list[list[str]]]: ...

    async def write_cells(self, sheet_id: str, cells: list[tuple[str, str]]) -> int: ...


def column_letter(index: int) -> str:
    """0 → A, 25 → Z, 26 → AA."""
    letters = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


@dataclass(frozen=True)
class Supplier:
    id: str  # "S4"
    name: str  # "PMA"
    company: str  # "PMA INDUSTRIER"


@dataclass
class SheetData:
    header: list[str]
    rows: list[SheetRow]  # every product row, with its sheet row number
    parts: list[KitPart]
    suppliers: dict[str, Supplier]

    def supplier_rows(self, supplier_id: str) -> list[SheetRow]:
        return [r for r in self.rows if r.get("supplier").upper() == supplier_id.upper()]

    def catalog(self, rows: Sequence[SheetRow]) -> list[CatalogProduct]:
        return products_from_rows(
            self.header, [[r.cells.get(h, "") for h in self.header] for r in rows]
        )


class PurchasingSheet:
    def __init__(self, sheets: Sheets, sheet_id: str) -> None:
        self.sheets = sheets
        self.sheet_id = sheet_id

    async def load(self) -> SheetData:
        products, multibox, suppliers = await self.sheets.get_ranges(
            self.sheet_id,
            [f"'{PRODUCTS_TAB}'!A1:CZ", f"'{MULTIBOX_TAB}'!A1:Z", f"'{SUPPLIERS_TAB}'!A1:F"],
        )
        header = [h.strip() for h in products[0]] if products else []
        rows = rows_from_values(header, products[1:], first_row=2)
        parts = parts_from_rows(multibox[0], multibox[1:]) if multibox else []
        found: dict[str, Supplier] = {}
        if suppliers:
            ix = {h.strip(): i for i, h in enumerate(suppliers[0])}
            for row in suppliers[1:]:

                def cell(name: str, row: list[str] = row) -> str:
                    i = ix.get(name)
                    return row[i].strip() if i is not None and i < len(row) else ""

                if cell("Company ID"):
                    found[cell("Company ID").upper()] = Supplier(
                        cell("Company ID").upper(), cell("Name"), cell("Company Name")
                    )
        return SheetData(header, rows, parts, found)

    async def write_fixes(self, header: list[str], fixes: Sequence[Fix]) -> int:
        """Write each fix's proposed value into its cell. Questions (no value) are skipped."""
        cells = []
        for fix in fixes:
            if fix.proposed is None or fix.column not in header:
                continue
            letter = column_letter(header.index(fix.column))
            cells.append((f"'{PRODUCTS_TAB}'!{letter}{fix.row}", fix.proposed))
        return await self.sheets.write_cells(self.sheet_id, cells)
