"""Turns a read order document into a plan, in plain code: Claude reads, code decides.

Nothing here writes anywhere. The plan says what would be created and asks
what code cannot decide on its own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum

from ..claude.schemas import OrderLine, PurchaseOrderExtraction
from ..odoo.lookups import OdooProduct

MONEY_TOLERANCE = 0.01
DEPOSIT_TOLERANCE = 1.00

# "PMA420125 F3" → base "PMA420125", finish "F3". One base code covers every
# finish of a model, so only the full code identifies a product.
_FINISH = re.compile(r"^(?P<base>.*?\S)\s*[-/ ]\s*(?P<finish>F\d+)$", re.IGNORECASE)


def split_vendor_code(code: str | None) -> tuple[str | None, str | None]:
    """Return (base code, finish suffix) from a supplier item code."""
    code = _norm(code)
    if not code:
        return None, None
    m = _FINISH.match(code)
    if not m:
        return code, None
    return m.group("base"), m.group("finish").upper()


class LineKind(StrEnum):
    EXISTING = "existing"
    NEW = "new"
    NEW_MULTIBOX = "new_multibox"
    UNRESOLVED = "unresolved"


class MatchedBy(StrEnum):
    INTERNAL_REFERENCE = "internal_reference"
    BARCODE = "barcode"
    VENDOR_CODE = "vendor_code"


@dataclass(frozen=True)
class SheetProduct:
    """One SKU's row in the Mansa purchasing sheet."""

    sku: str
    name: str | None = None
    supplier_ref: str | None = None
    barcode: str | None = None
    cost: float | None = None
    dimensions_mm: tuple[float, float, float] | None = None
    cartons_per_item: int | None = None
    items_per_carton: int | None = None
    category: str | None = None


@dataclass
class Question:
    line: int | None
    text: str
    options: list[str] = field(default_factory=list)


@dataclass
class PlanLine:
    index: int
    source_row: int | None
    sku: str | None
    name: str
    quantity: float | None
    unit_cost: float | None
    kind: LineKind
    vendor_code: str | None = None
    odoo_product: OdooProduct | None = None
    matched_by: MatchedBy | None = None
    sheet: SheetProduct | None = None
    cartons_per_item: int | None = None
    items_per_carton: int | None = None

    @property
    def needs_packaging(self) -> bool:
        return (self.items_per_carton or 0) > 1


@dataclass(frozen=True)
class Packing:
    cartons_per_item: int | None
    items_per_carton: int | None


def packing_of(line: OrderLine) -> Packing:
    """Boxes per item and items per box, from the carton rows the file printed.

    Several carton sizes under one product make it multibox. One size whose
    box count is a fraction of the pieces means several pieces share a box.
    """
    if len(line.cartons) > 1:
        return Packing(cartons_per_item=len(line.cartons), items_per_carton=1)
    if len(line.cartons) == 1:
        boxes = line.cartons[0].box_count
        if boxes and line.quantity and boxes < line.quantity:
            per_box = line.quantity / boxes
            if per_box == int(per_box):
                return Packing(cartons_per_item=1, items_per_carton=int(per_box))
        return Packing(cartons_per_item=1, items_per_carton=1)
    return Packing(cartons_per_item=None, items_per_carton=None)


@dataclass
class ArithmeticCheck:
    lines_with_wrong_total: list[int]
    sum_of_lines: float | None
    charges: float
    subtotal: float | None
    order_total: float | None
    deposit_percent: float | None
    deposit_amount: float | None
    balance_amount: float | None
    line_count: int = 0

    @property
    def _tolerance(self) -> float:
        # Allow a cent of rounding per line.
        return MONEY_TOLERANCE * max(1, self.line_count)

    @property
    def subtotal_matches(self) -> bool | None:
        if self.sum_of_lines is None or self.subtotal is None:
            return None
        return abs(self.sum_of_lines - self.subtotal) <= self._tolerance

    @property
    def expected_total(self) -> float | None:
        base = self.subtotal if self.subtotal is not None else self.sum_of_lines
        return None if base is None else round(base + self.charges, 2)

    @property
    def total_matches(self) -> bool | None:
        if self.expected_total is None or self.order_total is None:
            return None
        return abs(self.expected_total - self.order_total) <= self._tolerance

    @property
    def expected_deposit(self) -> float | None:
        if self.deposit_percent is None or self.order_total is None:
            return None
        return round(self.order_total * self.deposit_percent / 100, 2)

    @property
    def deposit_matches(self) -> bool | None:
        if self.expected_deposit is None or self.deposit_amount is None:
            return None
        return abs(self.expected_deposit - self.deposit_amount) <= DEPOSIT_TOLERANCE

    @property
    def payments_add_up(self) -> bool | None:
        if None in (self.deposit_amount, self.balance_amount, self.order_total):
            return None
        assert self.deposit_amount is not None and self.balance_amount is not None
        assert self.order_total is not None
        return abs(self.deposit_amount + self.balance_amount - self.order_total) <= MONEY_TOLERANCE


@dataclass
class Plan:
    lines: list[PlanLine]
    arithmetic: ArithmeticCheck
    questions: list[Question]
    unmapped_columns: list[str]

    def of_kind(self, kind: LineKind) -> list[PlanLine]:
        return [line for line in self.lines if line.kind == kind]

    @property
    def packagings(self) -> list[PlanLine]:
        return [line for line in self.lines if line.needs_packaging]


@dataclass
class Matches:
    """What the Odoo lookups found, keyed by the value that matched."""

    by_reference: dict[str, OdooProduct] = field(default_factory=dict)
    by_barcode: dict[str, OdooProduct] = field(default_factory=dict)
    by_vendor_code: dict[str, OdooProduct] = field(default_factory=dict)
    name_candidates: dict[int, list[OdooProduct]] = field(default_factory=dict)


def _norm(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def _money(value: float) -> str:
    return f"{value:,.2f}"


def check_arithmetic(extraction: PurchaseOrderExtraction) -> ArithmeticCheck:
    wrong: list[int] = []
    totals: list[float] = []
    for index, line in enumerate(extraction.lines):
        expected = (
            line.quantity * line.unit_cost
            if line.unit_cost is not None and line.quantity is not None
            else None
        )
        if line.line_total is not None:
            totals.append(line.line_total)
            if expected is not None and abs(expected - line.line_total) > MONEY_TOLERANCE:
                wrong.append(index)
        elif expected is not None:
            totals.append(expected)
    complete = bool(totals) and len(totals) == len(extraction.lines)
    header = extraction.header
    return ArithmeticCheck(
        lines_with_wrong_total=wrong,
        sum_of_lines=round(sum(totals), 2) if complete else None,
        charges=round(sum(c.amount for c in extraction.charges), 2),
        subtotal=header.subtotal,
        order_total=header.total,
        deposit_percent=header.deposit_percent,
        deposit_amount=header.deposit_amount,
        balance_amount=header.balance_amount,
        line_count=len(extraction.lines),
    )


def arithmetic_questions(check: ArithmeticCheck) -> list[Question]:
    questions = [
        Question(
            index,
            f"Line {index + 1}: quantity × unit cost does not equal the line total in the file.",
        )
        for index in check.lines_with_wrong_total
    ]
    if check.subtotal_matches is False:
        assert check.sum_of_lines is not None and check.subtotal is not None
        questions.append(
            Question(
                None,
                f"The lines add up to {_money(check.sum_of_lines)} but the file's subtotal is "
                f"{_money(check.subtotal)}.",
            )
        )
    if check.total_matches is False:
        assert check.expected_total is not None and check.order_total is not None
        questions.append(
            Question(
                None,
                f"Lines and charges add up to {_money(check.expected_total)} but the order "
                f"total is {_money(check.order_total)}.",
            )
        )
    if check.deposit_matches is False:
        assert check.expected_deposit is not None and check.deposit_amount is not None
        assert check.order_total is not None and check.deposit_percent is not None
        base = check.deposit_amount * 100 / check.deposit_percent
        questions.append(
            Question(
                None,
                f"The {check.deposit_percent:g}% deposit should be "
                f"{_money(check.expected_deposit)} on a total of {_money(check.order_total)}, "
                f"but the file asks for {_money(check.deposit_amount)}: "
                f"{check.deposit_percent:g}% of {_money(base)}. Was it worked out on an "
                f"earlier version of the order?",
            )
        )
    if check.payments_add_up is False:
        questions.append(
            Question(None, "The deposit and the final payment do not add up to the order total.")
        )
    return questions


def _match(
    line: OrderLine, sheet: SheetProduct | None, matches: Matches
) -> tuple[OdooProduct | None, MatchedBy | None]:
    sku = _norm(line.sku)
    if sku and sku in matches.by_reference:
        return matches.by_reference[sku], MatchedBy.INTERNAL_REFERENCE
    for barcode in (_norm(line.barcode), _norm(sheet.barcode) if sheet else None):
        if barcode and barcode in matches.by_barcode:
            return matches.by_barcode[barcode], MatchedBy.BARCODE
    # Only the full code, finish included: the base code is shared by every finish.
    code = _norm(line.vendor_code)
    if code and code in matches.by_vendor_code:
        return matches.by_vendor_code[code], MatchedBy.VENDOR_CODE
    return None, None


def build_plan(
    extraction: PurchaseOrderExtraction,
    matches: Matches,
    sheet: dict[str, SheetProduct],
) -> Plan:
    lines: list[PlanLine] = []
    questions: list[Question] = []

    for index, line in enumerate(extraction.lines):
        sku = _norm(line.sku)
        sheet_row = sheet.get(sku) if sku else None
        product, matched_by = _match(line, sheet_row, matches)
        packing = packing_of(line)

        # The purchasing sheet is the reference for carton data; the file fills gaps.
        cartons = (sheet_row.cartons_per_item if sheet_row else None) or packing.cartons_per_item
        per_carton = (sheet_row.items_per_carton if sheet_row else None) or packing.items_per_carton

        if product:
            kind = LineKind.EXISTING
        elif not sku:
            kind = LineKind.UNRESOLVED
            label = f"“{line.name}”" + (f" ({line.vendor_code})" if line.vendor_code else "")
            questions.append(Question(index, f"{label} has no SKU. Which SKU should it get?"))
        elif (cartons or 0) > 1:
            kind = LineKind.NEW_MULTIBOX
        else:
            kind = LineKind.NEW

        candidates = matches.name_candidates.get(index, [])
        if not product and candidates:
            kind = LineKind.UNRESOLVED
            questions.append(
                Question(
                    index,
                    f"No product has SKU {sku or '(none)'}, but these have a similar name. "
                    f"Is “{line.name}” one of them, or a new product?",
                    [f"{c.internal_reference or '—'} · {c.name}" for c in candidates]
                    + ["New product"],
                )
            )

        if sku and not sheet_row and not product:
            questions.append(
                Question(
                    index,
                    f"SKU {sku} is not in the purchasing sheet. Create it from the file's data alone?",
                )
            )

        lines.append(
            PlanLine(
                index=index,
                source_row=line.source_row,
                sku=sku,
                name=line.name,
                quantity=line.quantity,
                unit_cost=line.unit_cost,
                kind=kind,
                vendor_code=_norm(line.vendor_code),
                odoo_product=product,
                matched_by=matched_by,
                sheet=sheet_row,
                cartons_per_item=cartons,
                items_per_carton=per_carton,
            )
        )

    arithmetic = check_arithmetic(extraction)
    questions += arithmetic_questions(arithmetic)

    return Plan(
        lines=lines,
        arithmetic=arithmetic,
        questions=questions,
        unmapped_columns=list(extraction.unmapped_columns),
    )
