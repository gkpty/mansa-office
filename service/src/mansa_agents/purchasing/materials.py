"""Materials Mansa buys and sends to the factory: checking the matches, units, cost.

Claude reads the documents and proposes which material goes with which
products (claude/materials.py). This module checks every link against the
documents, converts units and works out the landed cost with fabric_cost.py.

Units:

* fabric is stocked in square metres, but sold by the metre of roll: one
  metre of a 1.40 m wide roll is 1.40 m². The width comes from the invoice;
  when no document gives it, 1.40 m is assumed and Pablo says so;
* leather is stocked in square feet; when it is sold in square metres it is
  converted at 10.7639 ft² per m²;
* the factory's consumption for fabric is in metres of roll, like the invoice.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from ..claude.materials import ConsumptionLine, MaterialDocument, MaterialLine, MaterialMatching
from ..exchange_rates import Rate
from .fabric_cost import Consumption, FabricCosting, FabricLine, FabricShipment, cost_fabrics

Kind = Literal["fabric", "leather"]
Unit = Literal["m", "m2", "sqf", "yd"]

SQF_PER_M2 = 10.7639
M_PER_YD = 0.9144
DEFAULT_WIDTH_M = 1.40
STOCK_UNIT: dict[Kind, Unit] = {"fabric": "m2", "leather": "sqf"}
UNIT_LABEL = {"m": "m", "m2": "m²", "sqf": "ft²", "yd": "yd"}

_UNITS: dict[str, Unit] = {
    "m": "m",
    "mt": "m",
    "mts": "m",
    "mtr": "m",
    "mtrs": "m",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "m2": "m2",
    "m²": "m2",
    "sqm": "m2",
    "sq m": "m2",
    "square meter": "m2",
    "square meters": "m2",
    "sqf": "sqf",
    "sqft": "sqf",
    "sq ft": "sqf",
    "sf": "sqf",
    "ft2": "sqf",
    "ft²": "sqf",
    "square feet": "sqf",
    "yd": "yd",
    "yds": "yd",
    "yard": "yd",
    "yards": "yd",
    # Chinese invoices
    "米": "m",
    "码": "yd",
    "平方米": "m2",
    "平米": "m2",
    "平方英尺": "sqf",
}


def unit_of(text: str | None) -> Unit | None:
    if not text:
        return None
    key = " ".join(text.strip().lower().replace(".", "").split())
    return _UNITS.get(key)


def parse_width(text: str | None) -> float | None:
    """A roll width in metres from '140cm', '1.4 m', '1,40m', '55"' or '140'."""
    if not text:
        return None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(cm|mm|m|\"|in|inch)?", text.lower())
    if not m:
        return None
    value = float(m.group(1).replace(",", "."))
    unit = m.group(2)
    if unit == "mm":
        value /= 1000
    elif unit == "cm" or (unit is None and value > 10):
        value /= 100
    elif unit in ('"', "in", "inch"):
        value *= 0.0254
    return round(value, 3) if 0.5 <= value <= 4 else None


def to_stock(qty: float, unit: Unit, kind: Kind, width_m: float) -> float | None:
    """A quantity in the material's stock unit (fabric m², leather ft²)."""
    if kind == "fabric":
        return {
            "m": qty * width_m,
            "yd": qty * M_PER_YD * width_m,
            "m2": qty,
            "sqf": qty / SQF_PER_M2,
        }.get(unit)
    return {"sqf": qty, "m2": qty * SQF_PER_M2}.get(unit)


# The documents, as Pablo keeps them ---------------------------------------------------


@dataclass(frozen=True)
class Doc:
    key: str  # the document number, or its file name when it has none
    filename: str
    document: MaterialDocument


def foreign(doc: Doc) -> str | None:
    """The document's currency when it is not US dollars."""
    currency = (doc.document.currency or "").strip().upper()
    return currency if currency and currency not in ("USD", "US$", "$") else None


def in_usd(docs: list[Doc], rates: Mapping[str, Rate]) -> tuple[list[Doc], list[str], list[str]]:
    """Every amount in US dollars. Returns the documents that could be used, a line
    per conversion, and a problem per document in another currency with no rate."""
    out: list[Doc] = []
    conversions: list[str] = []
    problems: list[str] = []
    for d in docs:
        currency = foreign(d)
        if currency is None:
            out.append(d)
            continue
        rate = rates.get(d.key)
        if rate is None or rate.currency != currency:
            problems.append(f"{d.key} is in {currency} and I have no rate to USD for it yet.")
            continue
        doc = d.document

        def usd(amount: float | None, rate: Rate = rate) -> float | None:
            return None if amount is None else round(rate.to_usd(amount), 4)

        converted = doc.model_copy(
            update={
                "currency": "USD",
                "lines": [
                    ln.model_copy(
                        update={"unit_price": usd(ln.unit_price), "line_total": usd(ln.line_total)}
                    )
                    for ln in doc.lines
                ],
                "charges": [c.model_copy(update={"amount": usd(c.amount)}) for c in doc.charges],
                "total": usd(doc.total),
            }
        )
        out.append(Doc(d.key, d.filename, converted))
        amount = (
            doc.total
            if doc.total is not None
            else sum((ln.line_total or 0.0) for ln in doc.lines)
            + sum(c.amount for c in doc.charges)
        )
        conversions.append(
            f"{d.key}: {amount:,.2f} {currency} = {rate.to_usd(amount):,.2f} USD ({rate.text()})"
        )
    return out, conversions, problems


def doc_key(text: str) -> str:
    """A document's name as it is compared. macOS writes a narrow no-break space
    before AM/PM in screenshot names and Claude writes it back as a plain one;
    compatibility forms and single spaces make the two the same."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def docs_from_state(saved: Iterable[Mapping[str, Any]]) -> list[Doc]:
    """Documents with unique keys, in the order they were read."""
    out: list[Doc] = []
    seen: set[str] = set()
    for item in saved:
        document = MaterialDocument.model_validate(item["document"])
        key = doc_key(document.number or item["filename"])
        if key in seen:
            key = f"{key} ({item['filename']})"
        seen.add(key)
        out.append(Doc(key, item["filename"], document))
    return out


@dataclass(frozen=True)
class OrderProduct:
    sku: str
    name: str
    supplier_ref: str
    fabric_name: str
    order_text: str  # how the factory's PI describes the line
    quantity: float
    factory_cost: float | None
    fabric_amount: float | None = None  # Mansa Purchasing's amount per piece


def matching_context(
    products: list[OrderProduct],
    docs: list[Doc],
    upholstery: list[dict[str, str]],
    notes: list[str],
) -> dict[str, Any]:
    """What Claude sees to match materials: everything by reference, nothing computed."""
    consumption = [
        {"index": i, **c.model_dump(exclude_none=True)} for i, c in enumerate(all_consumption(docs))
    ]
    return {
        "order_products": [
            {
                "sku": p.sku,
                "name": p.name,
                "factory_code": p.supplier_ref,
                "sheet_fabric_name": p.fabric_name,
                "factory_description": p.order_text,
                "pieces": p.quantity,
                "sheet_fabric_amount": p.fabric_amount,
            }
            for p in products
        ],
        "consumption": consumption,
        "material_invoices": [
            {
                "number": d.key,
                "vendor": d.document.vendor,
                "date": d.document.date,
                "ship_to": d.document.ship_to,
                "lines": [
                    {"ref": f"{d.key}#{i}", **ln.model_dump(exclude_none=True)}
                    for i, ln in enumerate(d.document.lines)
                ],
            }
            for d in docs
            if d.document.kind == "material_invoice"
        ],
        "shipping_and_duties": [
            {
                "number": d.key,
                "kind": d.document.kind,
                "vendor": d.document.vendor,
                "date": d.document.date,
                "refers_to": d.document.refers_to,
                "charges": [c.model_dump() for c in d.document.charges],
            }
            for d in docs
            if d.document.kind in ("shipping", "duties")
        ],
        "known_materials": upholstery,
        "gabriels_notes": notes,
    }


def all_consumption(docs: list[Doc]) -> list[ConsumptionLine]:
    return [c for d in docs if d.document.kind == "consumption" for c in d.document.consumption]


# Checked materials --------------------------------------------------------------------


@dataclass
class PurchaseLine:
    """One invoice line, kept in the vendor's unit for the purchase order."""

    doc: str
    index: int
    code: str | None
    quantity: float
    unit: Unit
    unit_price: float
    stock_qty: float  # the same quantity in the material's stock unit


@dataclass
class Material:
    sku: str
    name: str
    kind: Kind
    vendor: str | None
    vendor_code: str | None
    used_by: list[str]  # the order's products made with it
    # Each product's use per piece in stock units, and as the factory gave it.
    per_piece: dict[str, float]
    consumption_text: dict[str, str]
    width_m: float
    width_assumed: bool
    sure: bool
    reason: str
    lines: list[PurchaseLine] = field(default_factory=list)
    all_used: bool = False  # Gabriel: the factory made the pieces with what was sent

    @property
    def products(self) -> list[str]:
        return self.used_by

    @property
    def stock_unit(self) -> Unit:
        return STOCK_UNIT[self.kind]

    @property
    def purchase_unit(self) -> Unit | None:
        units = {ln.unit for ln in self.lines}
        return units.pop() if len(units) == 1 else None

    @property
    def bought(self) -> float:
        return sum(ln.stock_qty for ln in self.lines)


@dataclass
class MaterialsReview:
    materials: list[Material]
    costing: FabricCosting
    factory_cost: dict[str, float | None]
    charges: dict[str, dict[str, float]]  # invoice → shipping, duties, other
    questions: list[str]
    problems: list[str]
    conversions: list[str] = field(default_factory=list)  # one line per converted document
    absorbed: set[str] = field(default_factory=set)  # all of it charged, leftover included

    def product_cost(self, sku: str) -> float | None:
        base = self.factory_cost.get(sku)
        return None if base is None else round(base + self.costing.cost_of(sku), 2)


# A factory asks for a little more than it uses, so a shortage this small means
# the consumption figures were padded: the pieces were made with what was sent.
SMALL_SHORTAGE = 0.03


def fit_to_what_was_sent(
    materials: list[Material],
    quantity: Mapping[str, float],
    absorb_leftover: Collection[str],
    questions: list[str],
) -> tuple[set[str], set[str]]:
    """Make each material's use per piece agree with what was sent, where it can.

    Short by a little, or short and Gabriel says the pieces were made anyway:
    each piece's use is scaled down so the pieces share exactly what was sent.
    Short by more: a question, and the shortage stays a problem until answered.
    Gabriel says all of it went into the pieces and some is left: its leftover
    is charged to them. Returns the leftover to charge, and those materials.
    """
    absorb = set(absorb_leftover)
    absorbed: set[str] = set()
    for m in materials:
        if not m.lines or not m.per_piece:
            continue
        needed = sum(per * quantity.get(sku, 0.0) for sku, per in m.per_piece.items())
        bought = m.bought
        unit = UNIT_LABEL[m.stock_unit]
        if needed > bought + 1e-6:
            short = (needed - bought) / needed
            if not (m.all_used or short <= SMALL_SHORTAGE):
                questions.append(
                    f"The order needs {needed:,.2f} {unit} of {m.name} ({m.sku}) but "
                    f"{bought:,.2f} {unit} were sent. Did the factory make every piece with "
                    "what it received?"
                )
                continue
            scale = bought / needed
            for sku in m.per_piece:
                m.per_piece[sku] *= scale
                m.consumption_text[sku] = (
                    f"{m.consumption_text.get(sku, '')}; scaled by {scale:.1%} to the "
                    f"{bought:,.2f} {unit} sent, which made all the pieces"
                ).lstrip("; ")
            absorbed.add(m.sku)
        elif m.all_used:
            absorb.add(m.sku)
            absorbed.add(m.sku)
    return absorb, absorbed


def check_matching(
    matching: MaterialMatching,
    docs: list[Doc],
    products: list[OrderProduct],
) -> tuple[list[Material], list[str], list[str]]:
    """Materials whose every link points at something real; problems for the rest,
    and questions (a fabric amount in the sheet with no unit)."""
    by_key = {d.key: d for d in docs}
    consumption = all_consumption(docs)
    skus = {p.sku for p in products}
    by_sku = {p.sku: p for p in products}
    problems: list[str] = []
    questions: list[str] = []
    used_lines: dict[str, str] = {}
    out: list[Material] = []

    for m in matching.materials:
        width_m = m.width_m if m.width_m and 0.5 <= m.width_m <= 4 else None
        lines: list[tuple[Doc, int, MaterialLine]] = []
        for ref in m.invoice_lines:
            ref_doc, _, number = ref.rpartition("#")
            doc = by_key.get(doc_key(ref_doc))
            if doc is None or not number.isdigit() or int(number) >= len(doc.document.lines):
                problems.append(f"{m.material_sku}: invoice line {ref} is not in the documents.")
                continue
            if ref in used_lines:
                problems.append(f"{ref} is linked to both {used_lines[ref]} and {m.material_sku}.")
                continue
            used_lines[ref] = m.material_sku
            line = doc.document.lines[int(number)]
            lines.append((doc, int(number), line))
            width_m = width_m or parse_width(line.width)

        width_assumed = m.kind == "fabric" and width_m is None
        width = width_m or DEFAULT_WIDTH_M

        per_piece: dict[str, float] = {}
        consumption_text: dict[str, str] = {}
        used_by: list[str] = []
        for use in m.uses:
            if use.sku not in skus:
                problems.append(f"{m.material_sku}: {use.sku} is not in this order.")
                continue
            used_by.append(use.sku)
            if use.consumption_line is None or not 0 <= use.consumption_line < len(consumption):
                # No row on the factory's list: Mansa Purchasing's fabric amount,
                # in roll metres for fabric; leather's unit only once Gabriel says.
                sheet_amount = by_sku[use.sku].fabric_amount
                sheet_unit = unit_of(use.sheet_unit) or ("m" if m.kind == "fabric" else None)
                if not sheet_amount:
                    problems.append(
                        f"{use.sku}: no consumption per piece for {m.name}, neither on the "
                        "factory's list nor in the fabric amount column."
                    )
                elif sheet_unit is None:
                    # The sheet's amount is metres of fabric (PMA's list gives each
                    # item in both: 2.75 M of fabric or 44 SQF of leather).
                    questions.append(
                        f"How many ft² of {m.name} does one {use.sku} use? Mansa "
                        f"Purchasing's fabric amount ({sheet_amount:g}) is metres of fabric, "
                        "and the factory's consumption list isn't in this conversation."
                    )
                elif (stock := to_stock(sheet_amount, sheet_unit, m.kind, width)) is None:
                    problems.append(
                        f"{use.sku}: the fabric amount {sheet_amount:g} {UNIT_LABEL[sheet_unit]} "
                        f"can't be turned into {UNIT_LABEL[STOCK_UNIT[m.kind]]}."
                    )
                else:
                    per_piece[use.sku] = stock
                    consumption_text[use.sku] = (
                        f"{sheet_amount:g} {UNIT_LABEL[sheet_unit]} per piece (Mansa "
                        "Purchasing, fabric amount)"
                    )
                continue
            c = consumption[use.consumption_line]
            amount, printed = (
                (c.fabric_per_piece, c.fabric_unit)
                if m.kind == "fabric"
                else (c.leather_per_piece, c.leather_unit)
            )
            unit = unit_of(printed)
            stock = to_stock(amount, unit, m.kind, width) if amount and unit else None
            if stock is None:
                problems.append(
                    f"{use.sku}: the consumption list gives no {m.kind} use per piece I can "
                    f"turn into {UNIT_LABEL[STOCK_UNIT[m.kind]]} ({amount} {printed}, "
                    f"{c.material})."
                )
                continue
            per_piece[use.sku] = stock
            consumption_text[use.sku] = f"{amount:g} {printed} per piece ({c.material})"

        material = Material(
            sku=m.material_sku.strip(),
            name=m.name.strip(),
            kind=m.kind,
            vendor=m.vendor,
            vendor_code=m.vendor_code,
            used_by=used_by,
            per_piece=per_piece,
            consumption_text=consumption_text,
            width_m=width,
            width_assumed=width_assumed,
            sure=m.sure,
            reason=m.reason,
            all_used=m.all_used,
        )
        for doc, index, line in lines:
            unit = unit_of(line.unit)
            qty, price = line.quantity, line.unit_price
            if price is None and line.line_total is not None and qty:
                price = line.line_total / qty
            if unit is None or qty is None or price is None:
                problems.append(
                    f"{material.sku}: invoice {doc.key} line {index + 1} has no clear quantity, "
                    f"unit or price ({line.quantity} {line.unit} at {line.unit_price})."
                )
                continue
            stock = to_stock(qty, unit, m.kind, width)
            if stock is None:
                problems.append(
                    f"{material.sku}: {m.kind} bought in {UNIT_LABEL[unit]} can't be turned "
                    f"into {UNIT_LABEL[material.stock_unit]}."
                )
                continue
            material.lines.append(
                PurchaseLine(doc.key, index, line.code, qty, unit, price, round(stock, 4))
            )
        if not material.lines:
            problems.append(f"{material.sku}: no invoice for it yet.")
        out.append(material)
    return out, problems, questions


def review_materials(
    matching: MaterialMatching,
    docs: list[Doc],
    products: list[OrderProduct],
    *,
    factory: str,
    absorb_leftover: Collection[str] = (),
    rates: Mapping[str, Rate] | None = None,
) -> MaterialsReview:
    """Check the matches and work out what each product's material really costs.

    ``rates`` holds the rate to USD of each document (by key) in another
    currency; one without a rate is left out of the costing and reported.
    """
    docs, conversions, unconverted = in_usd(docs, rates or {})
    materials, problems, own_questions = check_matching(matching, docs, products)
    problems.extend(unconverted)
    questions = list(matching.questions) + own_questions
    for m in materials:
        if m.width_assumed and m.lines:
            questions.append(
                f"No document gives the roll width of {m.name} ({m.sku}). Is it "
                f"{DEFAULT_WIDTH_M:.2f} m?"
            )
    invoices = [d for d in docs if d.document.kind == "material_invoice"]

    # Charges per material invoice: its own, plus shipping and duties bills.
    charges: dict[str, dict[str, float]] = {d.key: defaultdict(float) for d in invoices}
    for d in invoices:
        for c in d.document.charges:
            charges[d.key][c.kind] += c.amount
    applies = {doc_key(c.document): [doc_key(k) for k in c.applies_to] for c in matching.charges}
    value = {d.key: sum((ln.line_total or 0.0) for ln in d.document.lines) for d in invoices}
    for d in docs:
        if d.document.kind not in ("shipping", "duties"):
            continue
        targets = [k for k in applies.get(d.key, []) if k in charges]
        if not targets:
            if len(invoices) == 1:
                targets = [invoices[0].key]
            else:
                targets = list(charges)
                questions.append(
                    f"Which material orders does {d.key}"
                    + (f" ({d.document.vendor})" if d.document.vendor else "")
                    + " cover? For now I spread it over all of them by value."
                )
        total_value = sum(value[k] for k in targets) or len(targets)
        for c in d.document.charges:
            for k in targets:
                share = (value[k] or 1.0) / total_value
                charges[k][c.kind] += c.amount * share

    # One shipment per material invoice. Lines not linked to a material still
    # carry their share of the freight.
    linked = {(ln.doc, ln.index): m for m in materials for ln in m.lines}
    shipments: list[FabricShipment] = []
    for d in invoices:
        lines: dict[str, list[tuple[float, float]]] = defaultdict(list)  # key → (stock qty, value)
        unit_of_key: dict[str, str] = {}
        for i, ln in enumerate(d.document.lines):
            material = linked.get((d.key, i))
            if material is not None:
                purchase = next(p for p in material.lines if (p.doc, p.index) == (d.key, i))
                lines[material.sku].append(
                    (purchase.stock_qty, purchase.quantity * purchase.unit_price)
                )
                unit_of_key[material.sku] = material.stock_unit
            elif ln.quantity:
                key = f"other: {d.key} line {i + 1}"
                lines[key].append((ln.quantity, ln.line_total or 0.0))
                unit_of_key[key] = unit_of(ln.unit) or (ln.unit or "")
        fabric_lines = []
        for key, parts in lines.items():
            qty = sum(q for q, _ in parts)
            total = sum(v for _, v in parts)
            if qty:
                fabric_lines.append(FabricLine(key, unit_of_key[key], total / qty, {factory: qty}))
        paid = charges[d.key]
        shipments.append(
            FabricShipment(
                d.document.vendor or d.key,
                fabric_lines,
                shipping=paid.get("shipping", 0.0),
                duties=paid.get("duties", 0.0),
                other=paid.get("other", 0.0),
            )
        )

    quantity = {p.sku: p.quantity for p in products}
    absorb_leftover, absorbed = fit_to_what_was_sent(
        materials, quantity, absorb_leftover, questions
    )
    consumption = [
        Consumption(sku, m.sku, qty, m.stock_unit)
        for m in materials
        if m.lines
        for sku, qty in m.per_piece.items()
    ]
    costing = cost_fabrics(
        shipments, consumption, quantity, factory=factory, absorb_leftover=absorb_leftover
    )
    problems.extend(costing.problems)
    # Leftover of lines that belong to no material is not this order's question.
    costing.leftover = {k: v for k, v in costing.leftover.items() if not k.startswith("other:")}
    return MaterialsReview(
        materials,
        costing,
        {p.sku: p.factory_cost for p in products},
        {k: dict(v) for k, v in charges.items()},
        questions,
        problems,
        conversions,
        absorbed,
    )


def money(value: float) -> str:
    return f"{value:,.2f}"


def materials_card(review: MaterialsReview, absorb: Collection[str]) -> dict[str, Any]:
    """The cost build-up Gabriel checks before anything is written."""
    by_product = {p.sku: p for p in review.costing.products}
    rows = []
    for m in review.materials:
        landed = review.costing.fabrics.get(m.sku)
        leftover = review.costing.leftover.get(m.sku, 0.0)
        unit = UNIT_LABEL[m.stock_unit]
        bought = "; ".join(
            f"{ln.quantity:g} {UNIT_LABEL[ln.unit]} at {money(ln.unit_price)} ({ln.doc})"
            for ln in m.lines
        )
        rows.append(
            {
                "sku": m.sku,
                "name": m.name,
                "kind": m.kind,
                "vendor": m.vendor or "",
                "vendor_code": m.vendor_code or "",
                "bought": bought,
                "unit": unit,
                "stock_qty": round(m.bought, 2),
                "width": m.width_m if m.kind == "fabric" else None,
                "width_assumed": m.width_assumed,
                "price": round(landed.unit_price, 4) if landed else None,
                "shipping": round(landed.shipping_per_unit, 4) if landed else None,
                "charges": round(landed.charges_per_unit, 4) if landed else None,
                "landed": round(landed.landed_per_unit, 4) if landed else None,
                "consumption": "; ".join(f"{k}: {v}" for k, v in m.consumption_text.items()),
                "used": round(
                    sum(
                        p.per_piece * p.pieces for p in review.costing.products if p.fabric == m.sku
                    ),
                    2,
                ),
                "leftover": leftover,
                "leftover_value": round(leftover * landed.landed_per_unit, 2) if landed else 0,
                "absorb": m.sku in absorb or m.sku in review.absorbed,
                "all_used": m.sku in review.absorbed,
                "sure": m.sure,
                "reason": m.reason,
                "products": m.products,
            }
        )
    products = []
    for m in review.materials:
        for sku in m.products:
            p = by_product.get(sku)
            products.append(
                {
                    "sku": sku,
                    "material": m.sku,
                    "factory_cost": review.factory_cost.get(sku),
                    "per_piece": round(p.per_piece, 3) if p else None,
                    "unit": UNIT_LABEL[m.stock_unit],
                    "material_cost": p.per_product if p else None,
                    "total": review.product_cost(sku) if p else None,
                }
            )
    return {
        "type": "materials",
        "open": True,
        "materials": rows,
        "products": products,
        "questions": review.questions,
        "problems": review.problems,
        "conversions": review.conversions,
    }
