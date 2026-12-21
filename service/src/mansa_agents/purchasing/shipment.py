"""The order after its products: the draft purchase order, the shipment and its landed costs.

Three things go to Odoo, each planned first (reads only) and written once
Gabriel confirms, the same way as products and materials:

* ``plan_purchase_order``: the factory's order as a draft purchase order. A kit
  whose parts are subcontracted (fabric Mansa supplies) is ordered as its parts:
  Odoo starts subcontracting only for parts bought directly (tested on staging).
* ``plan_arrival``: the expected arrival from the forwarder's documents, on the
  purchase order and so on its receipt.
* ``plan_landed_costs``: one draft landed cost per order on its receipts, first
  with estimates (freight quote, the duty rate Gabriel gives, local charges),
  then with the real bills as they come. Gabriel validates it in Odoo once the
  receipt is done; Odoo then spreads it over the products' cost.

Money is worked out here, in code: currency conversion at each document's
date, duties on the CIF value, and the per-product view.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any

from ..claude.logistics import LogisticsDocument
from ..exchange_rates import ExchangeRates, RateError, parse_day
from .catalog import KitPart
from .materials_odoo import _vendor
from .odoo_upload import PABLO_NOTE, Odoo, Status, Step, StepKind, UploadPlan, m2o_id

COST_LABEL: dict[str, str] = {
    "freight": "International freight",
    "insurance": "Insurance",
    "duty": "Import duty",
    "import_tax": "Import tax (ITBMS)",
    "customs": "Customs broker and fees",
    "local_transport": "Local transport",
    "handling": "Handling and storage",
    "other": "Other costs",
}
COST_ORDER = list(COST_LABEL)

# Mansa's landed-cost products in Odoo, by name, for each kind of cost. The
# first one found is used; its split method decides how Odoo spreads it.
LANDED_PRODUCTS: dict[str, tuple[str, ...]] = {
    "freight": ("International shipping",),
    "insurance": ("Other Costs",),
    "duty": ("Import Tariff",),
    "import_tax": ("Import Tax",),
    "customs": ("OTROS COSTOS DE IMPORTACION", "Other Costs"),
    "local_transport": ("OTROS COSTOS DE IMPORTACION", "Other Costs"),
    "handling": ("OTROS COSTOS DE IMPORTACION", "Other Costs"),
    "other": ("Other Costs",),
}
DEFAULT_SPLIT = "by_current_cost_price"
LANDED_TAG = "Pablo landed costs"


# The order -----------------------------------------------------------------------------


@dataclass
class OrderItem:
    """One product line of the factory's order, as the order document prices it."""

    sku: str
    name: str
    quantity: float
    unit_price: float

    @property
    def total(self) -> float:
        return self.quantity * self.unit_price


def goods_value(items: Sequence[OrderItem]) -> float:
    return sum(i.total for i in items)


# Costs ---------------------------------------------------------------------------------


@dataclass
class CostLine:
    """One cost of the shipment, in US dollars, and where it comes from."""

    cost_type: str
    description: str
    amount_usd: float
    source: str  # the file it was read from, or "estimate"
    actual: bool  # from a bill, rather than a quote or an estimate
    original: str = ""  # "12,000.00 CNY at 1 USD = 7.12 CNY on 2026-11-02", when converted

    @property
    def label(self) -> str:
        return COST_LABEL.get(self.cost_type, self.cost_type)


@dataclass
class EstimateInputs:
    """What Gabriel gives for the estimate: rates in percent, amounts in USD."""

    duty_percent: float | None = None
    import_tax_percent: float | None = None
    local_transport: float | None = None
    customs: float | None = None
    handling: float | None = None
    other: float | None = None


async def document_costs(
    doc: LogisticsDocument, filename: str, rates: ExchangeRates | None
) -> tuple[list[CostLine], list[str]]:
    """A document's amounts in US dollars, at the rate of its date. Problems, if any."""
    actual = doc.kind in ("invoice", "customs_declaration", "arrival_notice")
    lines: list[CostLine] = []
    problems: list[str] = []
    day = parse_day(doc.date)
    for item in doc.costs:
        currency = (item.currency or doc.currency or "USD").upper()
        amount, original = item.amount, ""
        if currency not in ("USD", "PAB"):  # the balboa is at par with the dollar
            if rates is None:
                problems.append(f"{filename}: {item.description} is in {currency}")
                continue
            try:
                rate = await rates.per_usd(currency, day)
            except RateError as e:
                problems.append(f"{filename}: no {currency} rate ({e})")
                continue
            amount = rate.to_usd(item.amount)
            original = f"{item.amount:,.2f} {currency} at {rate.text()}"
        lines.append(
            CostLine(item.cost_type, item.description, round(amount, 2), filename, actual, original)
        )
    return lines, problems


def estimate(
    goods: float, quoted: Sequence[CostLine], inputs: EstimateInputs
) -> tuple[list[CostLine], list[str]]:
    """The shipment's costs before the bills: the quote, plus duties and local charges.

    Panama charges import duty on the CIF value (goods, freight and insurance) and
    ITBMS on the CIF value plus the duty. What is still unknown is asked for.
    """
    lines = list(quoted)
    missing: list[str] = []
    if not any(c.cost_type == "freight" for c in quoted):
        missing.append("a freight quotation")
    cif = goods + sum(c.amount_usd for c in quoted if c.cost_type in ("freight", "insurance"))
    duty = 0.0
    if inputs.duty_percent is None:
        missing.append("the import duty rate")
    elif inputs.duty_percent:
        duty = round(cif * inputs.duty_percent / 100, 2)
        lines.append(
            CostLine("duty", f"{inputs.duty_percent:g}% of CIF {cif:,.2f}", duty, "estimate", False)
        )
    if inputs.import_tax_percent is None:
        missing.append("the import tax (ITBMS) rate")
    elif inputs.import_tax_percent:
        base = cif + duty
        lines.append(
            CostLine(
                "import_tax",
                f"{inputs.import_tax_percent:g}% of CIF plus duty {base:,.2f}",
                round(base * inputs.import_tax_percent / 100, 2),
                "estimate",
                False,
            )
        )
    for kind in ("local_transport", "customs", "handling", "other"):
        amount = getattr(inputs, kind)
        if amount is None:
            if kind == "local_transport" and not any(c.cost_type == kind for c in quoted):
                missing.append("local transport")
            continue
        if amount:
            lines.append(CostLine(kind, "your estimate", round(amount, 2), "estimate", False))
    return lines, missing


def merge_actuals(estimates: Sequence[CostLine], bills: Sequence[CostLine]) -> list[CostLine]:
    """The bills replace the estimates of their kind; kinds not billed yet stay estimated."""
    billed = {c.cost_type for c in bills}
    return [c for c in estimates if c.cost_type not in billed] + list(bills)


def by_type(lines: Sequence[CostLine]) -> dict[str, float]:
    out: dict[str, float] = {}
    for c in sorted(lines, key=lambda c: COST_ORDER.index(c.cost_type)):
        out[c.cost_type] = round(out.get(c.cost_type, 0.0) + c.amount_usd, 2)
    return out


@dataclass
class ProductLanded:
    sku: str
    quantity: float
    unit_price: float
    landed_unit: float


def per_product(items: Sequence[OrderItem], lines: Sequence[CostLine]) -> list[ProductLanded]:
    """Each product's cost once landed, spreading every cost by value.

    Odoo spreads each landed-cost product by its own split method (by quantity,
    volume or value) when the landed cost is validated, so its figures can
    differ a little; this is the view to check before.
    """
    goods = goods_value(items)
    extra = sum(c.amount_usd for c in lines)
    factor = 1 + extra / goods if goods else 1
    return [
        ProductLanded(i.sku, i.quantity, i.unit_price, round(i.unit_price * factor, 2))
        for i in items
    ]


def cost_card(
    kind: str,
    items: Sequence[OrderItem],
    lines: Sequence[CostLine],
    *,
    estimates: Sequence[CostLine] = (),
    missing: Sequence[str] = (),
) -> dict[str, Any]:
    """The landed costs as Pablo shows them: by kind of cost, against the estimate, by product."""
    estimated = by_type(estimates)
    goods = goods_value(items)
    total = round(sum(c.amount_usd for c in lines), 2)
    return {
        "type": "landed_costs",
        "kind": kind,  # "estimate" or "actual"
        "goods": round(goods, 2),
        "total": total,
        "percent": round(100 * total / goods, 1) if goods else None,
        "lines": [
            {**asdict(c), "label": c.label}
            for c in sorted(lines, key=lambda c: COST_ORDER.index(c.cost_type))
        ],
        "by_type": [
            {
                "type": t,
                "label": COST_LABEL[t],
                "amount": amount,
                "estimate": estimated.get(t),
            }
            for t, amount in by_type(lines).items()
        ],
        "products": [asdict(p) for p in per_product(items, lines)],
        "missing": list(missing),
    }


# Odoo: the purchase order ----------------------------------------------------------------


async def _kit_parts_to_buy(
    odoo: Odoo, sku: str, parts: Sequence[KitPart], vendor_id: int | None
) -> list[tuple[KitPart, int, float | None]] | None:
    """A kit's parts when they must be bought one by one: (part, variant id, factory price).

    None when the product is no kit, or no part is made by subcontracting.
    """
    mine = [p for p in parts if p.kit_sku == sku]
    if not mine:
        return None
    found = await odoo.search_read(
        "product.product",
        [["default_code", "in", [p.part_sku for p in mine]]],
        ["id", "default_code", "product_tmpl_id"],
    )
    variants = {r["default_code"]: r for r in found}
    if len(variants) < len(mine):
        return None
    templates = [m2o_id(r["product_tmpl_id"]) for r in variants.values()]
    subcontracted = await odoo.search_read(
        "mrp.bom", [["product_tmpl_id", "in", templates], ["type", "=", "subcontract"]], ["id"]
    )
    if not subcontracted:
        return None
    out = []
    for p in mine:
        v = variants[p.part_sku]
        price = None
        if vendor_id:
            info = await odoo.search_read(
                "product.supplierinfo",
                [
                    ["product_tmpl_id", "=", m2o_id(v["product_tmpl_id"])],
                    ["partner_id", "=", vendor_id],
                ],
                ["price"],
                limit=1,
            )
            price = info[0]["price"] if info else None
        out.append((p, v["id"], price))
    return out


async def plan_purchase_order(
    odoo: Odoo,
    *,
    vendor_name: str,
    reference: str,
    currency: str | None,
    items: Sequence[OrderItem],
    parts: Sequence[KitPart] = (),
    charges: Sequence[tuple[str, float]] = (),
    document_total: float | None = None,
) -> UploadPlan:
    """The factory's order as a draft purchase order. Reads only."""
    problems: list[str] = []
    vendor = await _vendor(odoo, vendor_name)
    if vendor is None:
        problems.append(f"no single vendor named like {vendor_name} in Odoo")
    code = (currency or "USD").upper()
    found_currency = await odoo.search_read(
        "res.currency", [["name", "=", code], ["active", "=", True]], ["id"], limit=1
    )
    if not found_currency:
        problems.append(f"the {code} currency is not active in Odoo")

    lines: list[dict[str, Any]] = []
    summary: list[str] = []
    for item in items:
        kit = await _kit_parts_to_buy(odoo, item.sku, parts, vendor["id"] if vendor else None)
        if kit:
            boxes = sum(p.qty for p, _, _ in kit)
            for part, variant, price in kit:
                unit = price if price is not None else round(item.unit_price / boxes, 2)
                lines.append(
                    {
                        "sku": part.part_sku,
                        "product_id": variant,
                        "qty": item.quantity * part.qty,
                        "price": unit,
                        "kit": item.sku,
                    }
                )
            summary.append(f"{item.sku} × {item.quantity:g} as its {len(kit)} parts")
            continue
        found = await odoo.search_read(
            "product.product", [["default_code", "=", item.sku]], ["id"], limit=1
        )
        if not found:
            problems.append(f"{item.sku} is not in Odoo")
            continue
        lines.append(
            {
                "sku": item.sku,
                "product_id": found[0]["id"],
                "qty": item.quantity,
                "price": item.unit_price,
            }
        )

    total = round(sum(ln["qty"] * ln["price"] for ln in lines), 2)
    notes = [f"{d}: {a:,.2f} {code}" for d, a in charges]
    existing = (
        await odoo.search_read(
            "purchase.order",
            [["partner_id", "=", vendor["id"]], ["partner_ref", "=", reference]],
            ["id", "name", "state"],
            limit=1,
        )
        if vendor
        else []
    )
    text = (
        f"Draft purchase order to {vendor['name'] if vendor else vendor_name} for {reference}: "
        f"{len(lines)} line(s), {total:,.2f} {code}"
    )
    if summary:
        text += "; " + "; ".join(summary)
    check = []
    if document_total is not None:
        charged = sum(a for _, a in charges)
        expected = round(document_total - charged, 2)
        if abs(expected - total) > 1:
            check.append(
                f"the document's products come to {expected:,.2f}, the lines to {total:,.2f}"
            )
    if notes:
        check.append("extra charges listed as notes, not lines: " + "; ".join(notes))
    step = Step(
        StepKind.PURCHASE_ORDER,
        reference,
        Status.EXISTS if existing else (Status.QUESTION if problems else Status.CREATE),
        text + (f" (already {existing[0]['name']}, {existing[0]['state']})" if existing else ""),
        {
            "vendor_id": vendor["id"] if vendor else None,
            "currency_id": found_currency[0]["id"] if found_currency else None,
            "lines": lines,
            "notes": notes,
            "total": total,
        },
        "; ".join(problems + check),
        existing[0]["id"] if existing else None,
    )
    return UploadPlan(vendor["id"] if vendor else None, step.values["currency_id"], [step])


async def apply_purchase_order(odoo: Odoo, plan: UploadPlan, *, run_id: str) -> Step:
    """Create the draft purchase order, unless it exists by now."""
    [step] = plan.steps
    if step.status != Status.CREATE:
        return step
    v = step.values
    again = await odoo.search_read(
        "purchase.order",
        [["partner_id", "=", v["vendor_id"]], ["partner_ref", "=", step.sku]],
        ["id"],
        limit=1,
    )
    if again:
        step.status, step.odoo_id = Status.EXISTS, again[0]["id"]
        return step
    order_lines: list[Any] = [
        [
            0,
            0,
            {"product_id": ln["product_id"], "product_qty": ln["qty"], "price_unit": ln["price"]},
        ]
        for ln in v["lines"]
    ]
    order_lines += [[0, 0, {"display_type": "line_note", "name": n}] for n in v["notes"]]
    [step.odoo_id] = await odoo.call(
        "purchase.order",
        "create",
        vals_list=[
            {
                "partner_id": v["vendor_id"],
                "partner_ref": step.sku,
                "currency_id": v["currency_id"],
                "order_line": order_lines,
            }
        ],
    )
    await odoo.call(
        "purchase.order",
        "message_post",
        ids=[step.odoo_id],
        body=f"{PABLO_NOTE} (purchasing agent), run {run_id}, from {step.sku}. "
        "A draft: review it and confirm it in Odoo.",
    )
    return step


async def order_record(odoo: Odoo, po_id: int) -> dict[str, Any] | None:
    found = await odoo.search_read(
        "purchase.order",
        [["id", "=", po_id]],
        ["id", "name", "state", "date_planned", "partner_ref", "amount_total"],
        limit=1,
    )
    return found[0] if found else None


# Odoo: expected arrival --------------------------------------------------------------------


def plan_arrival(order: dict[str, Any], eta: dt.date) -> Step:
    current = parse_day(str(order.get("date_planned") or ""))
    if current == eta:
        return Step(StepKind.PO_ARRIVAL, order["name"], Status.EXISTS, f"Expected arrival {eta}")
    step = Step(
        StepKind.PO_ARRIVAL,
        order["name"],
        Status.UPDATE,
        f"Expected arrival {current or 'not set'} → {eta}",
        {"date": eta.isoformat()},
        "",
        order["id"],
    )
    step.changes = {"date_planned": f"{eta.isoformat()} 12:00:00"}
    return step


async def apply_arrival(odoo: Odoo, step: Step, *, note: str) -> None:
    if step.status != Status.UPDATE or step.odoo_id is None:
        return
    await odoo.call("purchase.order", "write", ids=[step.odoo_id], vals=step.changes)
    await odoo.call("purchase.order", "message_post", ids=[step.odoo_id], body=note)


# Odoo: landed costs ------------------------------------------------------------------------


@dataclass
class LandedTarget:
    """The order's receipts and Pablo's draft landed cost on them, as Odoo has them now."""

    receipts: list[dict[str, Any]] = field(default_factory=list)
    landed: dict[str, Any] | None = None

    @property
    def received(self) -> bool:
        return bool(self.receipts) and all(r["state"] == "done" for r in self.receipts)


async def landed_target(odoo: Odoo, po: dict[str, Any]) -> LandedTarget:
    receipts = await odoo.search_read(
        "stock.picking",
        [["origin", "=", po["name"]], ["picking_type_code", "=", "incoming"]],
        ["id", "name", "state"],
    )
    landed = await odoo.search_read(
        "stock.landed.cost",
        [["description", "ilike", f"{LANDED_TAG}: {po['name']}"]],
        ["id", "name", "state"],
        limit=1,
    )
    return LandedTarget(receipts, landed[0] if landed else None)


async def _landed_products(odoo: Odoo) -> dict[str, tuple[int, str]]:
    found = await odoo.search_read(
        "product.product",
        [["landed_cost_ok", "=", True]],
        ["id", "name", "split_method_landed_cost"],
    )
    by_name = {r["name"].strip().lower(): r for r in found}
    out: dict[str, tuple[int, str]] = {}
    for kind, names in LANDED_PRODUCTS.items():
        for name in names:
            if r := by_name.get(name.lower()):
                out[kind] = (r["id"], r.get("split_method_landed_cost") or DEFAULT_SPLIT)
                break
    return out


async def plan_landed_costs(
    odoo: Odoo, po: dict[str, Any], lines: Sequence[CostLine], *, actual: bool
) -> Step:
    """Pablo's draft landed cost for the order: created, or its lines replaced. Reads only."""
    target = await landed_target(odoo, po)
    products = await _landed_products(odoo)
    problems = []
    cost_lines: list[dict[str, Any]] = []
    for kind, amount in by_type(lines).items():
        if kind not in products:
            problems.append(f"no landed-cost product for {COST_LABEL[kind]} in Odoo")
            continue
        product_id, split = products[kind]
        sources = {c.source for c in lines if c.cost_type == kind}
        estimated = all(not c.actual for c in lines if c.cost_type == kind)
        cost_lines.append(
            {
                "product_id": product_id,
                "name": COST_LABEL[kind]
                + (" (estimate)" if estimated else "")
                + f" · {', '.join(sorted(sources))}",
                "price_unit": amount,
                "split_method": split,
            }
        )
    if target.landed and target.landed["state"] != "draft":
        problems.append(f"{target.landed['name']} is already validated; I won't change it")
    total = round(sum(c["price_unit"] for c in cost_lines), 2)
    word = "actual" if actual else "estimated"
    status = Status.QUESTION if problems else (Status.UPDATE if target.landed else Status.CREATE)
    step = Step(
        StepKind.LANDED_COST,
        po["name"],
        status,
        f"Draft landed cost on {po['name']}'s receipt"
        + (f" ({', '.join(r['name'] for r in target.receipts)})" if target.receipts else "")
        + f": {word} {total:,.2f} USD, "
        + ", ".join(f"{COST_LABEL[k]} {a:,.2f}" for k, a in by_type(lines).items()),
        {
            "cost_lines": cost_lines,
            "picking_ids": [r["id"] for r in target.receipts],
            "description": f"{LANDED_TAG}: {po['name']} ({word})",
        },
        "; ".join(problems),
        target.landed["id"] if target.landed else None,
    )
    return step


async def apply_landed_costs(odoo: Odoo, step: Step, *, note: str) -> Step:
    if step.status not in (Status.CREATE, Status.UPDATE):
        return step
    v = step.values
    vals: dict[str, Any] = {
        "description": v["description"],
        "cost_lines": ([[5, 0, 0]] if step.odoo_id else [])
        + [[0, 0, line] for line in v["cost_lines"]],
    }
    if v["picking_ids"]:
        vals["picking_ids"] = [[6, 0, v["picking_ids"]]]
    if step.odoo_id:
        await odoo.call("stock.landed.cost", "write", ids=[step.odoo_id], vals=vals)
    else:
        vals["date"] = dt.date.today().isoformat()
        [step.odoo_id] = await odoo.call("stock.landed.cost", "create", vals_list=[vals])
    await odoo.call("stock.landed.cost", "message_post", ids=[step.odoo_id], body=note)
    return step
