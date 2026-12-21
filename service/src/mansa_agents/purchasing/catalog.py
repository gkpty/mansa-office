"""Rows of the Mansa purchasing sheet, as the products and kit parts to put in Odoo.

The sheet is the source of truth: Pablo checks it first and corrects it there,
then uploads from it. Columns are found by their header, not their position.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogProduct:
    sku: str
    name: str
    short_name: str
    barcode: str | None
    supplier_id: str | None
    supplier_ref: str | None
    category: str | None
    subcategory: str | None
    factory_cost: float | None
    product_cost: float | None
    cartons_per_item: int
    items_per_carton: int
    volume_cbm: float | None


@dataclass(frozen=True)
class KitPart:
    """One box of a multibox product, from the "multibox products" tab."""

    kit_sku: str
    box: str
    part_sku: str
    barcode: str | None
    name: str
    package_dimensions: str | None
    qty: int
    # Share of the kit's fabric in this part, from the optional "fabric share"
    # column (1, 0.6 or 60%); None when blank: the fabric is split like the price.
    fabric_share: float | None = None


def _cell(row: Sequence[str], index: dict[str, int], header: str) -> str:
    i = index.get(header)
    return row[i].strip() if i is not None and i < len(row) else ""


def _text(value: str) -> str | None:
    return value or None


def _number(value: str) -> float | None:
    cleaned = value.replace("$", "").replace(",", "").strip()
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def _share(value: str) -> float | None:
    """'60%', '0.6' or '1' as a fraction; blank or unreadable is None."""
    percent = value.strip().endswith("%")
    n = _number(value.replace("%", ""))
    if n is None or n < 0:
        return None
    return n / 100 if percent or n > 1 else n


def _count(value: str, default: int = 1) -> int:
    n = _number(value)
    return int(n) if n and n >= 1 else default


def _index(header: Sequence[str]) -> dict[str, int]:
    index: dict[str, int] = {}
    for i, name in enumerate(header):
        index.setdefault(name.strip(), i)
    return index


def products_from_rows(
    header: Sequence[str], rows: Sequence[Sequence[str]]
) -> list[CatalogProduct]:
    """Products from the "products" tab. Section rows (no SKU) are skipped."""
    ix = _index(header)
    products: list[CatalogProduct] = []
    for row in rows:
        sku = _cell(row, ix, "sku")
        if not sku:
            continue
        products.append(
            CatalogProduct(
                sku=sku,
                name=_cell(row, ix, "name") or _cell(row, ix, "parent name") or sku,
                short_name=_cell(row, ix, "parent name") or _cell(row, ix, "name"),
                barcode=_text(_cell(row, ix, "barcode")),
                supplier_id=_text(_cell(row, ix, "supplier")),
                supplier_ref=_text(_cell(row, ix, "supplier ref")),
                category=_text(_cell(row, ix, "Category")),
                subcategory=_text(_cell(row, ix, "Subcategory")),
                factory_cost=_number(_cell(row, ix, "factory cost")),
                product_cost=_number(_cell(row, ix, "Product Cost")),
                cartons_per_item=_count(_cell(row, ix, "Cartons per item")),
                items_per_carton=_count(_cell(row, ix, "items per carton")),
                volume_cbm=_number(_cell(row, ix, "Volume CBM")),
            )
        )
    return products


def parts_from_rows(header: Sequence[str], rows: Sequence[Sequence[str]]) -> list[KitPart]:
    """Kit parts from the "multibox products" tab."""
    ix = _index(header)
    parts: list[KitPart] = []
    for row in rows:
        kit, part = _cell(row, ix, "kit sku"), _cell(row, ix, "part sku")
        if not kit or not part:
            continue
        parts.append(
            KitPart(
                kit_sku=kit,
                box=_cell(row, ix, "box name"),
                part_sku=part,
                barcode=_text(_cell(row, ix, "barcode")),
                name=_cell(row, ix, "Name") or part,
                package_dimensions=_text(_cell(row, ix, "package dimensions")),
                qty=_count(_cell(row, ix, "qty per kit")),
                fabric_share=_share(_cell(row, ix, "fabric share")),
            )
        )
    return parts
