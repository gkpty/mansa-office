"""Checks an order document against the purchasing sheet, line by line.

The same order arrives several times: Gabriel's container loading list, the
order sheet with Mansa SKUs, then the supplier's proforma invoice. Between
them, quantities get split across finishes, prices appear, sizes get
corrected and the supplier sometimes changes a material. This module lines a
document up with the sheet rows for the order and reports every difference.

It decides only what plain rules can: a supplier code and its finish suffix
identify a product. When one model comes in several finishes and the codes do
not say which SKU is which, it asks.
"""

from __future__ import annotations

import difflib
from collections import defaultdict
from dataclasses import dataclass, field
from enum import StrEnum

from ..claude.schemas import OrderLine, PurchaseOrderExtraction
from .plan import SheetProduct, split_vendor_code
from .sizes import size_mm

DIMENSION_TOLERANCE_MM = 5.0
PRICE_TOLERANCE = 0.01


class FindingKind(StrEnum):
    NOT_IN_SHEET = "not_in_sheet"
    MISSING_FROM_DOCUMENT = "missing_from_document"
    AMBIGUOUS = "ambiguous"
    NO_SUPPLIER_CODE = "no_supplier_code"
    FINISH_DIFFERS = "finish_differs"
    DIMENSIONS_DIFFER = "dimensions_differ"
    PRICE_DIFFERS = "price_differs"


@dataclass
class Finding:
    kind: FindingKind
    text: str
    lines: list[int] = field(default_factory=list)
    skus: list[str] = field(default_factory=list)
    options: list[str] = field(default_factory=list)


@dataclass
class Match:
    line: int
    sku: str


@dataclass
class Reconciliation:
    matches: list[Match]
    findings: list[Finding]

    def of_kind(self, kind: FindingKind) -> list[Finding]:
        return [f for f in self.findings if f.kind == kind]


def _key(code: str | None) -> str | None:
    """Compare codes without regard to case or spacing: 'pma420125  f3' == 'PMA420125 F3'."""
    if not code or not code.strip() or code.strip().upper() == "N/A":
        return None
    return " ".join(code.upper().split())


def _label(index: int, line: OrderLine) -> str:
    parts = [line.vendor_code or "no code", line.name]
    if line.description:
        parts.append(" ".join(line.description.split()))
    if line.quantity is not None:
        parts.append(f"{line.quantity:g} pcs")
    return f"Line {index + 1}: " + " · ".join(parts)


def _row_label(row: SheetProduct) -> str:
    return f"{row.sku} · {row.name or ''} ({row.supplier_ref or 'no ref'})"


def _fmt_mm(dims: tuple[float, float, float]) -> str:
    return " × ".join(f"{d:g}" for d in dims) + " mm"


def reconcile(
    extraction: PurchaseOrderExtraction, sheet_rows: list[SheetProduct]
) -> Reconciliation:
    """Line up ``extraction`` with the sheet rows for the same order."""
    findings: list[Finding] = []
    matches: list[Match] = []
    taken: set[str] = set()
    asked: set[str] = set()

    by_full: dict[str, list[SheetProduct]] = defaultdict(list)
    by_base: dict[str, list[SheetProduct]] = defaultdict(list)
    for row in sheet_rows:
        full = _key(row.supplier_ref)
        if full:
            by_full[full].append(row)
            base, _ = split_vendor_code(full)
            if base:
                by_base[base].append(row)

    # 1. The full code, finish included, names exactly one SKU.
    pending: list[int] = []
    for index, line in enumerate(extraction.lines):
        rows = [r for r in by_full.get(_key(line.vendor_code) or "", []) if r.sku not in taken]
        if len(rows) == 1:
            matches.append(Match(index, rows[0].sku))
            taken.add(rows[0].sku)
        else:
            pending.append(index)

    # 2. Group what is left by base code and pair one-to-one where that is the only reading.
    groups: dict[str, list[int]] = defaultdict(list)
    for index in pending:
        line = extraction.lines[index]
        base, _ = split_vendor_code(_key(line.vendor_code))
        if base is None:
            findings.append(_no_code_finding(index, line, sheet_rows, taken))
        else:
            groups[base].append(index)

    for base, indexes in groups.items():
        rows = [r for r in by_base.get(base, []) if r.sku not in taken]
        if not rows:
            for index in indexes:
                findings.append(
                    Finding(
                        FindingKind.NOT_IN_SHEET,
                        f"{_label(index, extraction.lines[index])} is not in the purchasing "
                        "sheet. Add it as a new product?",
                        lines=[index],
                    )
                )
        elif len(indexes) == 1 and len(rows) == 1:
            index, row = indexes[0], rows[0]
            matches.append(Match(index, row.sku))
            taken.add(row.sku)
            _, finish = split_vendor_code(_key(extraction.lines[index].vendor_code))
            _, row_finish = split_vendor_code(_key(row.supplier_ref))
            if finish != row_finish:
                findings.append(
                    Finding(
                        FindingKind.FINISH_DIFFERS,
                        f"{_label(index, extraction.lines[index])} matches {row.sku} by model "
                        f"code, but the sheet has supplier ref {row.supplier_ref}. Update the "
                        "sheet's supplier ref?",
                        lines=[index],
                        skus=[row.sku],
                    )
                )
        else:
            asked.update(r.sku for r in rows)
            findings.append(
                Finding(
                    FindingKind.AMBIGUOUS,
                    f"{base} comes in {len(indexes)} line(s) here and {len(rows)} SKU(s) in the "
                    "sheet, and the codes do not say which is which. "
                    + " | ".join(_label(i, extraction.lines[i]) for i in indexes),
                    lines=list(indexes),
                    skus=[r.sku for r in rows],
                    options=[_row_label(r) for r in rows] + ["New product"],
                )
            )

    # 3. Sheet rows nothing in the document accounts for.
    for row in sheet_rows:
        if row.sku not in taken and row.sku not in asked:
            findings.append(
                Finding(
                    FindingKind.MISSING_FROM_DOCUMENT,
                    f"{_row_label(row)} is in the sheet for this order but not in the document.",
                    skus=[row.sku],
                )
            )

    # 4. Compare each matched pair.
    rows_by_sku = {r.sku: r for r in sheet_rows}
    for match in matches:
        findings += _compare(match.line, extraction.lines[match.line], rows_by_sku[match.sku])

    return Reconciliation(matches=matches, findings=findings)


def _no_code_finding(
    index: int, line: OrderLine, rows: list[SheetProduct], taken: set[str]
) -> Finding:
    names = {r.sku: (r.name or r.sku) for r in rows if r.sku not in taken}
    close = difflib.get_close_matches(
        line.name.lower(), [n.lower() for n in names.values()], n=3, cutoff=0.4
    )
    options = [_row_label(r) for r in rows if r.sku in names and (r.name or r.sku).lower() in close]
    return Finding(
        FindingKind.NO_SUPPLIER_CODE,
        f"{_label(index, line)} has no supplier code, so it cannot be matched by code. "
        "Is it one of these, or a new product?",
        lines=[index],
        options=options + ["New product"],
    )


def _compare(index: int, line: OrderLine, row: SheetProduct) -> list[Finding]:
    out: list[Finding] = []
    doc = size_mm(line.size, line.size_unit)
    if (
        doc
        and row.dimensions_mm
        and any(
            abs(a - b) > DIMENSION_TOLERANCE_MM for a, b in zip(doc, row.dimensions_mm, strict=True)
        )
    ):
        out.append(
            Finding(
                FindingKind.DIMENSIONS_DIFFER,
                f"{row.sku}: the document says {_fmt_mm(doc)}, the sheet says "
                f"{_fmt_mm(row.dimensions_mm)}.",
                lines=[index],
                skus=[row.sku],
            )
        )
    if (
        line.unit_cost is not None
        and row.cost is not None
        and abs(line.unit_cost - row.cost) > PRICE_TOLERANCE
    ):
        out.append(
            Finding(
                FindingKind.PRICE_DIFFERS,
                f"{row.sku}: unit price {line.unit_cost:,.2f} here, cost "
                f"{row.cost:,.2f} in the sheet.",
                lines=[index],
                skus=[row.sku],
            )
        )
    return out
