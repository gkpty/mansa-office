"""Materials in the purchasing sheet: the upholstery and suppliers tabs against
the invoices, and the rows and cells to change.

Code decides every change here; each comes back as a Fix Gabriel ticks.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping

from .fabric_cost import FabricCosting
from .materials import Material
from .purchasing_sheet import SUPPLIERS_TAB, UPHOLSTERY_TAB, Supplier
from .sheet_check import Fix, SheetRow, fabric_fixes

NEW_ROW = 0  # row number of a fix that adds a row instead of changing a cell

# Words every textile company has: they say nothing about which one it is.
COMMON_WORDS = {
    "ltd",
    "co",
    "inc",
    "the",
    "and",
    "company",
    "limited",
    "textile",
    "textiles",
    "trade",
    "trading",
    "foreign",
    "import",
    "export",
    "group",
    "industrial",
}


def _plain(text: str) -> str:
    """Lower case, compatibility forms, letters and digits only (Chinese kept)."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return "".join(ch for ch in text if ch.isalnum())


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", text.casefold())} - COMMON_WORDS


def find_supplier(name: str | None, suppliers: Mapping[str, Supplier]) -> Supplier | None:
    """The suppliers tab row for a vendor named on an invoice.

    The same name (any case or punctuation, Chinese included) wins; otherwise the
    row sharing the most distinctive words, at least two when the name has two.
    """
    if not name or not name.strip():
        return None
    plain = _plain(name)
    for s in suppliers.values():
        if plain and plain in {_plain(s.name), _plain(s.company)}:
            return s
    words = _words(name)
    if not words:
        return None
    best, score = None, 0
    for s in suppliers.values():
        shared = len(words & _words(f"{s.name} {s.company}"))
        if shared > score:
            best, score = s, shared
    return best if score >= min(2, len(words)) else None


def next_supplier_id(existing: Mapping[str, Supplier], taken: set[str]) -> str:
    numbers = [
        int(m.group(1))
        for key in [*existing, *taken]
        if (m := re.fullmatch(r"SM(\d+)", key.strip().upper()))
    ]
    return f"SM{max(numbers, default=0) + 1}"


def _same_ref(sheet: str, invoice: str) -> bool:
    """'JBLS25501' and 'JBLS25501-01', '6032-01' and '6032-1#' are the same code."""
    a, b = _plain(sheet), _plain(invoice)
    if not a or not b:
        return True
    return a in b or b in a or re.sub(r"0+(\d)", r"\1", a) == re.sub(r"0+(\d)", r"\1", b)


def _who(supplier_id: str, suppliers: Mapping[str, Supplier]) -> str:
    s = suppliers.get(supplier_id)
    return f"{supplier_id} ({s.company or s.name})" if s else f"{supplier_id or 'blank'}"


def upholstery_fixes(
    materials: list[Material],
    upholstery: list[dict[str, str]],
    suppliers: Mapping[str, Supplier],
) -> list[Fix]:
    """Each material's upholstery row against its invoice: supplier, ref and type.

    Then every upholstery row whose supplier is not in the suppliers tab.
    """
    by_sku = {u.get("sku", ""): u for u in upholstery if u.get("sku")}
    fixes: list[Fix] = []

    def fix(rule: str, row: dict[str, str], column: str, proposed: str | None, why: str) -> Fix:
        return Fix(
            rule,
            row.get("sku", ""),
            int(row.get("_row") or 0),
            column,
            row.get(column, ""),
            proposed,
            why,
            tab=UPHOLSTERY_TAB,
        )

    for m in materials:
        row = by_sku.get(m.sku)
        if row is None or not row.get("_row"):
            continue
        invoices = ", ".join(sorted({ln.doc for ln in m.lines})) or "its invoice"
        vendor = find_supplier(m.vendor, suppliers)
        current = row.get("Supplier", "").strip()
        if vendor and current != vendor.id:
            fixes.append(
                fix(
                    "upholstery_supplier",
                    row,
                    "Supplier",
                    vendor.id,
                    f"{m.name} is bought from {m.vendor} on {invoices}, which is "
                    f"{_who(vendor.id, suppliers)}; the row says {_who(current, suppliers)}.",
                )
            )
        if m.vendor_code and not _same_ref(row.get("Supplier Ref", ""), m.vendor_code):
            fixes.append(
                fix(
                    "upholstery_ref",
                    row,
                    "Supplier Ref",
                    m.vendor_code,
                    f"{invoices} calls it {m.vendor_code}. Keep the row's ref if the vendor "
                    "uses both.",
                )
            )
        if not row.get("type", "").strip():
            fixes.append(fix("upholstery_type", row, "type", m.kind, f"{m.name} is {m.kind}."))

    checked = {f.sku for f in fixes if f.rule == "upholstery_supplier"}
    for u in upholstery:
        supplier_id = u.get("Supplier", "").strip()
        if u.get("sku") in checked or not supplier_id or supplier_id in suppliers:
            continue
        fixes.append(
            fix(
                "upholstery_unknown_supplier",
                u,
                "Supplier",
                None,
                f"{supplier_id} is not in the suppliers tab.",
            )
        )
    return fixes


def sheet_changes(
    materials: list[Material],
    costing: FabricCosting,
    rows: list[SheetRow],
    upholstery: list[dict[str, str]],
    suppliers: Mapping[str, Supplier],
) -> tuple[list[Fix], dict[str, str]]:
    """New supplier and upholstery rows, fixes to existing upholstery rows, then each
    product row's fabric columns. Also returns each new material's vendor name:
    its supplier ID is looked up again when the row is written."""
    fixes: list[Fix] = []
    vendor_id: dict[str, str] = {}
    taken: set[str] = set()
    for m in sorted(materials, key=lambda m: m.vendor or ""):
        if not m.vendor or m.vendor in vendor_id:
            continue
        found = find_supplier(m.vendor, suppliers)
        if found:
            vendor_id[m.vendor] = found.id
            continue
        new_id = next_supplier_id(suppliers, taken)
        taken.add(new_id)
        vendor_id[m.vendor] = new_id
        fixes.append(
            Fix(
                "new_supplier_row",
                new_id,
                NEW_ROW,
                f"{SUPPLIERS_TAB}: {new_id}",
                "",
                f"{new_id} | {m.vendor}",
                f"Material vendor for {m.name}; not in the suppliers tab yet.",
                tab=SUPPLIERS_TAB,
            )
        )
    known = {u.get("sku", "") for u in upholstery}
    vendors: dict[str, str] = {}
    for m in materials:
        if m.sku in known:
            continue
        vendors[m.sku] = m.vendor or ""
        fixes.append(
            Fix(
                "new_upholstery_row",
                m.sku,
                NEW_ROW,
                f"{UPHOLSTERY_TAB}: {m.sku}",
                "",
                " | ".join(
                    [m.sku, vendor_id.get(m.vendor or "", ""), m.name, m.vendor_code or "", m.kind]
                ),
                "New material: sku | supplier | name | supplier ref | type.",
                tab=UPHOLSTERY_TAB,
            )
        )
    fixes.extend(upholstery_fixes(materials, upholstery, suppliers))
    widths = {m.sku: m.width_m for m in materials if m.kind == "fabric" and m.width_m}
    fixes.extend(fabric_fixes(rows, costing, widths))
    return fixes, vendors


def new_rows(
    fixes: list[Fix], vendors: Mapping[str, str], suppliers_after: Mapping[str, Supplier]
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """The supplier rows, then the upholstery rows to add. An upholstery row's
    supplier is looked up in the suppliers tab as it is once the supplier rows
    are in, so it is right whichever supplier rows were ticked."""
    supplier_rows = []
    for f in fixes:
        if f.rule == "new_supplier_row":
            new_id, name = ([p.strip() for p in (f.proposed or "").split("|")] + [""])[:2]
            supplier_rows.append({"Company ID": new_id, "Name": name, "Company Name": name})
    added = {
        r["Company ID"]: Supplier(r["Company ID"], r["Name"], r["Company Name"])
        for r in supplier_rows
    }
    known = {**suppliers_after, **added}
    upholstery_rows = []
    for f in fixes:
        if f.rule != "new_upholstery_row":
            continue
        sku, _, name, ref, kind = ([p.strip() for p in (f.proposed or "").split("|")] + [""] * 5)[
            :5
        ]
        found = find_supplier(vendors.get(sku), known)
        upholstery_rows.append(
            {
                "sku": sku,
                "Supplier": found.id if found else "",
                "name": name,
                "Supplier Ref": ref,
                "type": kind,
            }
        )
    return supplier_rows, upholstery_rows
