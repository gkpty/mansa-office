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
UPHOLSTERY_TAB = "upholstery"


class Sheets(Protocol):
    async def get_ranges(self, sheet_id: str, ranges: list[str]) -> list[list[list[str]]]: ...

    async def write_cells(self, sheet_id: str, cells: list[tuple[str, str]]) -> int: ...

    async def append_rows(self, sheet_id: str, tab: str, rows: list[list[str]]) -> int: ...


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

    async def load_tab(self, tab: str) -> list[dict[str, str]]:
        """A tab's rows as {header: value}, for tabs like upholstery and suppliers.
        Each row also has "_row", its row number on the sheet."""
        [values] = await self.sheets.get_ranges(self.sheet_id, [f"'{tab}'!A1:Z"])
        if not values:
            return []
        header = [h.strip() for h in values[0]]
        return [
            {
                "_row": str(number),
                **{h: (row[i].strip() if i < len(row) else "") for i, h in enumerate(header) if h},
            }
            for number, row in enumerate(values[1:], start=2)
            if any(cell.strip() for cell in row)
        ]

    async def write_tab_fixes(self, fixes: Sequence[Fix]) -> int:
        """Write fixes on tabs other than products, each under its column's header."""
        written = 0
        for tab in sorted({f.tab for f in fixes}):
            [values] = await self.sheets.get_ranges(self.sheet_id, [f"'{tab}'!A1:Z1"])
            header = [h.strip() for h in values[0]] if values else []
            cells = [
                (f"'{tab}'!{column_letter(header.index(f.column))}{f.row}", f.proposed)
                for f in fixes
                if f.tab == tab and f.proposed is not None and f.column in header
            ]
            written += await self.sheets.write_cells(self.sheet_id, cells)
        return written

    async def append(self, tab: str, rows: Sequence[dict[str, str]]) -> int:
        """Add rows at the end of a tab, each value under its header."""
        if not rows:
            return 0
        [values] = await self.sheets.get_ranges(self.sheet_id, [f"'{tab}'!A1:Z1"])
        header = [h.strip() for h in values[0]] if values else []
        missing = {k for row in rows for k in row} - set(header)
        if missing:
            raise ValueError(f"The {tab} tab has no column for {', '.join(sorted(missing))}.")
        return await self.sheets.append_rows(
            self.sheet_id, tab, [[row.get(h, "") for h in header] for row in rows]
        )
