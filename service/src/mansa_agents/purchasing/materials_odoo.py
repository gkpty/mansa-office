"""Materials Mansa bought for an order, into Odoo: plan first, then write.

What Pablo makes, each step create, update, exists or question:

1. Units of measure: fabric is stocked in m², leather in ft². A fabric sold by
   the metre of roll gets a unit "Roll metre 1.40 m" worth 1.40 m², so vendor
   prices and purchase orders stay in the vendor's unit while stock and BoMs
   are in m². Leather sold in m² is bought in m² and stocked in ft².
2. The material vendors, when Odoo doesn't have them.
3. A product per material, priced at its landed cost per stock unit.
4. The vendor's price for it, in the vendor's unit.
5. A draft purchase order per material invoice, delivered straight to the
   factory (dropship to the subcontractor), so Odoo knows the fabric is there.
6. A subcontracting BoM per product: the factory makes it with the material
   Mansa supplied. The factory's price stays on its vendor price line.
7. The product's cost: factory price plus material at landed cost, on
   products Pablo made.

Like odoo_upload.py: planning only reads; applying looks every record up again
before creating it, so nothing is made twice.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from .catalog import KitPart
from .materials import SQF_PER_M2, UNIT_LABEL, Material, MaterialsReview, Unit
from .odoo_upload import (
    PABLO_NOTE,
    Odoo,
    Status,
    Step,
    StepKind,
    UploadPlan,
    _made_by_pablo,
    m2o_id,
)

STOCK_UOM_NAMES: dict[str, tuple[str, ...]] = {
    "m2": ("m²", "m2", "Square Meter", "Square Meters", "Square Metre"),
    "sqf": ("ft²", "ft2", "Square Feet", "Square Foot", "sq ft"),
}
MATERIAL_CATEGORIES = ("Upholstery", "Fabrics", "Fabric", "Leather", "Raw Materials", "Materials")


def roll_uom_name(width_m: float) -> str:
    return f"Roll metre {width_m:.2f} m"


@dataclass(frozen=True)
class Purchase:
    """What one material invoice becomes: a draft PO delivered to the factory."""

    doc: str
    vendor: str
    lines: list[tuple[Material, float, Unit, float]]  # material, qty, unit, unit price


def purchases(review: MaterialsReview) -> list[Purchase]:
    by_doc: dict[str, list[tuple[Material, float, Unit, float]]] = {}
    vendor: dict[str, str] = {}
    for m in review.materials:
        for ln in m.lines:
            by_doc.setdefault(ln.doc, []).append((m, ln.quantity, ln.unit, ln.unit_price))
            vendor[ln.doc] = m.vendor or ""
    return [Purchase(doc, vendor[doc], lines) for doc, lines in by_doc.items()]


async def _fields(odoo: Odoo, model: str) -> set[str]:
    found = await odoo.call(model, "fields_get", attributes=["type"])
    return set(found)


def _pick(fields: set[str], *names: str) -> str | None:
    return next((n for n in names if n in fields), None)


async def _uom_ids(odoo: Odoo) -> dict[str, dict[str, Any]]:
    """Every unit of measure by name, with what it is relative to."""
    uoms = await odoo.search_read(
        "uom.uom", [], ["id", "name", "relative_factor", "relative_uom_id"]
    )
    return {u["name"]: u for u in uoms}


def _root(uoms_by_id: dict[int, dict[str, Any]], uom_id: int) -> int:
    seen = set()
    while uom_id not in seen:
        seen.add(uom_id)
        parent = m2o_id(uoms_by_id.get(uom_id, {}).get("relative_uom_id"))
        if parent is None:
            return uom_id
        uom_id = parent
    return uom_id


async def _vendor(odoo: Odoo, name: str) -> dict[str, Any] | None:
    words = [w for w in name.replace(",", " ").replace(".", " ").split() if len(w) > 2][:2]
    if not words:
        return None
    domain: list[Any] = [["name", "ilike", w] for w in words]
    found = await odoo.search_read(
        "res.partner", [*domain, ["supplier_rank", ">", 0]], ["id", "name"]
    )
    if not found:
        found = await odoo.search_read(
            "res.partner", [*domain, ["is_company", "=", True]], ["id", "name"]
        )
    return found[0] if len(found) == 1 else None


async def plan_materials(
    odoo: Odoo,
    review: MaterialsReview,
    *,
    factory_vendor: str,
    parts: Sequence[KitPart] = (),
) -> UploadPlan:
    """What writing this order's materials to Odoo would do. Reads only.

    A kit can't be subcontracted: Odoo receives a kit as its parts and starts no
    subcontracting for them (tested on staging). So a kit with bought material is
    bought as its parts: each part gets the factory as vendor at its share of the
    kit's price, the parts that use the material a subcontracting BoM with their
    share of it, and each part's cost is its price share plus its material share.
    """
    steps: list[Step] = []
    questions: list[str] = []
    materials = [m for m in review.materials if m.lines]
    for m in review.materials:
        if not m.lines:
            questions.append(f"{m.name} ({m.sku}) waits for its invoice.")

    factory = await _vendor(odoo, factory_vendor)
    if factory is None:
        questions.append(f"The factory {factory_vendor!r} is not a single vendor in Odoo.")

    # 1. Units --------------------------------------------------------------------
    uoms = await _uom_ids(odoo)
    by_id = {u["id"]: u for u in uoms.values()}
    stock_uom: dict[str, int | None] = {}
    for stock_unit in {m.stock_unit for m in materials}:
        found = next((uoms[n]["id"] for n in STOCK_UOM_NAMES[stock_unit] if n in uoms), None)
        stock_uom[stock_unit] = found
        if found is None:
            questions.append(f"Odoo has no unit for {UNIT_LABEL[stock_unit]}; add it in Inventory.")
    purchase_uom: dict[str, str] = {}  # material sku → uom name it is bought in
    for m in materials:
        unit = m.purchase_unit
        base = stock_uom.get(m.stock_unit)
        if unit is None:
            questions.append(f"{m.sku}: its invoice lines are in different units.")
            continue
        if unit == m.stock_unit:
            purchase_uom[m.sku] = (
                next(n for n in STOCK_UOM_NAMES[unit] if n in uoms) if base else ""
            )
            continue
        if m.kind == "fabric" and unit in ("m", "yd"):
            factor = m.width_m * (0.9144 if unit == "yd" else 1.0)
            name = roll_uom_name(m.width_m) if unit == "m" else f"Roll yard {m.width_m:.2f} m"
        elif m.kind == "leather" and unit == "m2":
            other = next((uoms[n] for n in STOCK_UOM_NAMES["m2"] if n in uoms), None)
            if other and base and _root(by_id, other["id"]) == _root(by_id, base):
                purchase_uom[m.sku] = other["name"]  # Odoo already converts m² and ft²
                continue
            factor, name = SQF_PER_M2, "m² of leather"
        else:
            questions.append(
                f"{m.sku}: bought in {UNIT_LABEL[unit]}, stocked in {UNIT_LABEL[m.stock_unit]}."
            )
            continue
        purchase_uom[m.sku] = name
        if any(s.kind == StepKind.UOM and s.sku == name for s in steps):
            continue
        existing = uoms.get(name)
        steps.append(
            Step(
                StepKind.UOM,
                name,
                Status.EXISTS if existing else (Status.CREATE if base else Status.QUESTION),
                f"{name} = {factor:g} {UNIT_LABEL[m.stock_unit]}",
                {"name": name, "relative_factor": round(factor, 6), "base": m.stock_unit},
                "" if base or existing else f"no {UNIT_LABEL[m.stock_unit]} unit in Odoo",
                existing["id"] if existing else None,
            )
        )

    # 2. Vendors ------------------------------------------------------------------
    vendors: dict[str, int | None] = {}
    for name in sorted({m.vendor for m in materials if m.vendor}):
        found = await _vendor(odoo, name)
        vendors[name] = found["id"] if found else None
        steps.append(
            Step(
                StepKind.VENDOR,
                name,
                Status.EXISTS if found else Status.CREATE,
                f"{found['name'] if found else name} (material vendor)",
                {"name": name, "is_company": True, "supplier_rank": 1},
                "",
                found["id"] if found else None,
            )
        )
    for m in materials:
        if not m.vendor:
            questions.append(f"{m.sku}: the invoice doesn't say who sold it.")

    # 3–4. Material products and their vendor prices -------------------------------
    category = await _material_category(odoo)
    if category is None:
        questions.append(
            "No product category for materials in Odoo (such as Upholstery or Raw Materials)."
        )
    existing = {
        r["default_code"]: r
        for r in await odoo.search_read(
            "product.template",
            [
                [
                    "default_code",
                    "in",
                    [m.sku for m in materials]
                    + review_products(review)
                    + [p.part_sku for p in parts if p.kit_sku in review_products(review)],
                ]
            ],
            ["id", "default_code", "standard_price", "uom_id"],
        )
    }
    pablos = await _made_by_pablo(odoo, [r["id"] for r in existing.values()])
    for m in materials:
        landed = review.costing.fabrics[m.sku].landed_per_unit
        record = existing.get(m.sku)
        problems = []
        if category is None:
            problems.append("no materials category")
        if stock_uom.get(m.stock_unit) is None:
            problems.append(f"no {UNIT_LABEL[m.stock_unit]} unit")
        step = Step(
            StepKind.MATERIAL,
            m.sku,
            Status.EXISTS if record else (Status.QUESTION if problems else Status.CREATE),
            f"{m.name} ({m.kind}), {landed:,.2f} per {UNIT_LABEL[m.stock_unit]} landed",
            {
                "name": f"{m.name} {m.kind}",
                "default_code": m.sku,
                "type": "consu",
                "is_storable": True,
                "sale_ok": False,
                "purchase_ok": True,
                "categ_id": category or False,
                "uom_id": stock_uom.get(m.stock_unit) or False,
                "standard_price": round(landed, 4),
            },
            "; ".join(problems) if not record else "",
            record["id"] if record else None,
        )
        if record and abs((record.get("standard_price") or 0) - landed) > 0.005:
            if record["id"] in pablos:
                step.status = Status.UPDATE
                step.changes = {"standard_price": round(landed, 4)}
                step.note = f"cost {record.get('standard_price') or 0:,.2f} → {landed:,.2f}"
            else:
                step.note = "made by someone else; its cost is left as it is"
        steps.append(step)

        prices = {ln.unit_price for ln in m.lines}
        line = None
        vendor_id = vendors.get(m.vendor or "")
        if record and vendor_id:
            found = await odoo.search_read(
                "product.supplierinfo",
                [["partner_id", "=", vendor_id], ["product_tmpl_id", "=", record["id"]]],
                ["id"],
                limit=1,
            )
            line = found[0] if found else None
        bought_in = m.purchase_unit
        steps.append(
            Step(
                StepKind.MATERIAL_PRICE,
                m.sku,
                Status.EXISTS
                if line
                else (
                    Status.QUESTION
                    if len(prices) != 1 or m.sku not in purchase_uom
                    else Status.CREATE
                ),
                f"{m.vendor}: {m.vendor_code or m.sku} at {min(prices):,.2f} per "
                f"{purchase_uom.get(m.sku) or (UNIT_LABEL[bought_in] if bought_in else '?')}",
                {
                    "vendor": m.vendor or "",
                    "product_code": m.vendor_code or False,
                    "price": min(prices),
                    "uom": purchase_uom.get(m.sku, ""),
                },
                "" if len(prices) == 1 else "its invoice lines have different prices",
                line["id"] if line else None,
            )
        )

    # 5. Draft purchase orders delivered to the factory ----------------------------
    dropship = await odoo.search_read(
        "stock.picking.type", [["code", "=", "dropship"]], ["id", "name"], limit=1
    )
    if not dropship:
        questions.append(
            "Odoo has no dropship operation type, so fabric POs can't go to the factory."
        )
    for p in purchases(review):
        vendor_id = vendors.get(p.vendor)
        found_po = (
            await odoo.search_read(
                "purchase.order",
                [["partner_id", "=", vendor_id], ["partner_ref", "=", p.doc]],
                ["id", "name"],
                limit=1,
            )
            if vendor_id
            else []
        )
        problems = []
        if not dropship:
            problems.append("no dropship operation type")
        if factory is None:
            problems.append("factory vendor not found")
        total = sum(q * price for _, q, _, price in p.lines)
        steps.append(
            Step(
                StepKind.MATERIAL_PO,
                p.doc,
                Status.EXISTS if found_po else (Status.QUESTION if problems else Status.CREATE),
                f"Draft PO to {p.vendor} for invoice {p.doc}, delivered to {factory_vendor}: "
                + ", ".join(f"{q:g} {UNIT_LABEL[u]} {m.name}" for m, q, u, _ in p.lines)
                + f" ({total:,.2f})",
                {
                    "vendor": p.vendor,
                    "lines": [
                        {
                            "material": m.sku,
                            "qty": q,
                            "uom": purchase_uom.get(m.sku, ""),
                            "price": price,
                        }
                        for m, q, _, price in p.lines
                    ],
                    "picking_type_id": dropship[0]["id"] if dropship else False,
                    "factory_id": factory["id"] if factory else False,
                },
                "; ".join(problems),
                found_po[0]["id"] if found_po else None,
            )
        )

    # 6–7. Subcontracting BoMs and product costs ----------------------------------
    kits = (
        {
            m2o_id(b["product_tmpl_id"])
            for b in await odoo.search_read(
                "mrp.bom",
                [
                    ["product_tmpl_id", "in", [r["id"] for r in existing.values()]],
                    ["type", "=", "phantom"],
                ],
                ["product_tmpl_id"],
            )
        }
        if existing
        else set()
    )
    for sku in review_products(review):
        record = existing.get(sku)
        uses = [m for m in materials if sku in m.per_piece]
        if not uses:
            continue
        problems = []
        if record is None:
            problems.append(f"{sku} is not in Odoo yet")
        if factory is None:
            problems.append("factory vendor not found")
        if record is not None and record["id"] in kits:
            kit_parts = [p for p in parts if p.kit_sku == sku]
            if kit_parts:
                steps.extend(
                    await _part_steps(
                        odoo, review, sku, uses, kit_parts, existing, pablos, factory, problems
                    )
                )
            else:
                problems.append("it is a kit and its parts aren't in the multibox tab")
                steps.append(
                    Step(
                        StepKind.SUBCONTRACT_BOM,
                        sku,
                        Status.QUESTION,
                        "Kit parts",
                        {},
                        "; ".join(problems),
                    )
                )
        else:
            bom = None
            if record:
                boms = await odoo.search_read(
                    "mrp.bom",
                    [["product_tmpl_id", "=", record["id"]], ["type", "=", "subcontract"]],
                    ["id"],
                    limit=1,
                )
                bom = boms[0] if boms else None
            steps.append(
                Step(
                    StepKind.SUBCONTRACT_BOM,
                    sku,
                    Status.EXISTS if bom else (Status.QUESTION if problems else Status.CREATE),
                    f"Made by {factory_vendor} with "
                    + ", ".join(
                        f"{m.per_piece[sku]:.3g} {UNIT_LABEL[m.stock_unit]} {m.name}" for m in uses
                    ),
                    {
                        "lines": [[m.sku, round(m.per_piece[sku], 4)] for m in uses],
                        "factory_id": factory["id"] if factory else False,
                    },
                    "; ".join(problems),
                    bom["id"] if bom else None,
                )
            )
        cost = review.product_cost(sku)
        if record is None or cost is None:
            continue
        steps.append(
            _cost_step(
                sku,
                record,
                cost,
                pablos,
                f"Cost {cost:,.2f}: factory {review.factory_cost.get(sku) or 0:,.2f} + material "
                f"{review.costing.cost_of(sku):,.2f}",
            )
        )

    return UploadPlan(factory["id"] if factory else None, None, steps, questions)


def _cost_step(
    sku: str, record: dict[str, Any], cost: float, pablos: set[int], summary: str
) -> Step:
    current = record.get("standard_price") or 0.0
    if abs(current - cost) <= 0.005:
        status, note = Status.EXISTS, ""
    elif record["id"] in pablos:
        status, note = Status.UPDATE, f"cost {current:,.2f} → {cost:,.2f}"
    else:
        status, note = Status.EXISTS, f"made by someone else; cost {current:,.2f} left as it is"
    step = Step(StepKind.PRODUCT_COST, sku, status, summary, {}, note, record["id"])
    if status == Status.UPDATE:
        step.changes = {"standard_price": cost}
    return step


async def _part_steps(
    odoo: Odoo,
    review: MaterialsReview,
    kit_sku: str,
    uses: list[Material],
    kit_parts: Sequence[KitPart],
    existing: dict[str, dict[str, Any]],
    pablos: set[int],
    factory: dict[str, Any] | None,
    problems: list[str],
) -> list[Step]:
    """A kit bought as its parts: the factory's price and the material, by share."""
    boxes = sum(p.qty for p in kit_parts)
    price_share = {p.part_sku: p.qty / boxes for p in kit_parts}
    given = {p.part_sku: p.fabric_share or 0.0 for p in kit_parts if p.fabric_share is not None}
    if given and sum(given.values()) > 0:
        total = sum(given.values())
        fabric_share = {p.part_sku: given.get(p.part_sku, 0.0) / total for p in kit_parts}
        split = "fabric share column"
    else:
        fabric_share = dict(price_share)
        split = "split like the price"
    kit_price = review.factory_cost.get(kit_sku) or 0.0
    kit_material = review.costing.cost_of(kit_sku)
    steps: list[Step] = []
    for p in kit_parts:
        record = existing.get(p.part_sku)
        missing = list(problems) + ([f"{p.part_sku} is not in Odoo yet"] if record is None else [])
        price = round(kit_price * price_share[p.part_sku] / p.qty, 2)
        share = fabric_share[p.part_sku]
        info = (
            await odoo.search_read(
                "product.supplierinfo",
                [["product_tmpl_id", "=", record["id"]], ["partner_id", "=", factory["id"]]],
                ["id"],
                limit=1,
            )
            if record and factory
            else []
        )
        steps.append(
            Step(
                StepKind.PART_PRICE,
                p.part_sku,
                Status.EXISTS if info else (Status.QUESTION if missing else Status.CREATE),
                f"{p.name}: bought from the factory at {price:,.2f} "
                f"({price_share[p.part_sku]:.0%} of {kit_sku}'s {kit_price:,.2f})",
                {"price": price, "factory_id": factory["id"] if factory else False},
                "; ".join(missing),
                info[0]["id"] if info else None,
            )
        )
        if share > 0:
            bom = (
                await odoo.search_read(
                    "mrp.bom",
                    [["product_tmpl_id", "=", record["id"]], ["type", "=", "subcontract"]],
                    ["id"],
                    limit=1,
                )
                if record
                else []
            )
            lines = [[m.sku, round(m.per_piece[kit_sku] * share / p.qty, 4)] for m in uses]
            steps.append(
                Step(
                    StepKind.SUBCONTRACT_BOM,
                    p.part_sku,
                    Status.EXISTS if bom else (Status.QUESTION if missing else Status.CREATE),
                    f"{p.name} made by the factory with "
                    + ", ".join(
                        f"{qty:.3g} {UNIT_LABEL[m.stock_unit]} {m.name}"
                        for m, (_, qty) in zip(uses, lines, strict=True)
                    )
                    + f" ({share:.0%} of the kit's, {split})",
                    {"lines": lines, "factory_id": factory["id"] if factory else False},
                    "; ".join(missing),
                    bom[0]["id"] if bom else None,
                )
            )
        if record is not None:
            material = kit_material * share / p.qty
            steps.append(
                _cost_step(
                    p.part_sku,
                    record,
                    round(price + material, 2),
                    pablos,
                    f"Cost {price + material:,.2f}: factory {price:,.2f} + material {material:,.2f}",
                )
            )
    return steps


def review_products(review: MaterialsReview) -> list[str]:
    seen: dict[str, None] = {}
    for m in review.materials:
        for sku in m.products:
            seen[sku] = None
    return list(seen)


async def _material_category(odoo: Odoo) -> int | None:
    for name in MATERIAL_CATEGORIES:
        found = await odoo.search_read("product.category", [["name", "=ilike", name]], ["id"])
        if len(found) == 1:
            return int(found[0]["id"])
    return None


# Applying ----------------------------------------------------------------------------

MATERIAL_ORDER = [
    StepKind.UOM,
    StepKind.VENDOR,
    StepKind.MATERIAL,
    StepKind.MATERIAL_PRICE,
    StepKind.MATERIAL_PO,
    StepKind.PART_PRICE,
    StepKind.SUBCONTRACT_BOM,
    StepKind.PRODUCT_COST,
]


async def apply_materials(odoo: Odoo, plan: UploadPlan, *, run_id: str) -> list[Step]:
    """Write the plan's create and update steps, in order, looking each record up again."""
    note = f"{PABLO_NOTE} (purchasing agent), run {run_id}."
    done: list[Step] = []
    todo = sorted(
        plan.by_status(Status.CREATE) + plan.by_status(Status.UPDATE),
        key=lambda s: MATERIAL_ORDER.index(s.kind),
    )
    po_fields = (
        await _fields(odoo, "purchase.order")
        if any(s.kind == StepKind.MATERIAL_PO for s in todo)
        else set()
    )
    line_fields = await _fields(odoo, "purchase.order.line") if po_fields else set()
    price_fields = (
        await _fields(odoo, "product.supplierinfo")
        if any(s.kind == StepKind.MATERIAL_PRICE for s in todo)
        else set()
    )

    async def uom_id(name: str) -> int | None:
        if not name:
            return None
        found = await odoo.search_read("uom.uom", [["name", "=", name]], ["id"], limit=1)
        return found[0]["id"] if found else None

    async def vendor_id(name: str) -> int | None:
        found = await _vendor(odoo, name)
        return found["id"] if found else None

    async def template(code: str) -> dict[str, Any] | None:
        found = await odoo.search_read(
            "product.template", [["default_code", "=", code]], ["id", "product_variant_id"], limit=1
        )
        return found[0] if found else None

    for step in todo:
        if step.status == Status.UPDATE:
            assert step.odoo_id is not None
            await odoo.call("product.template", "write", ids=[step.odoo_id], vals=step.changes)
            await _note(odoo, step.odoo_id, f"Updated by Pablo, run {run_id}: {step.note}.")
            done.append(step)
            continue

        if step.kind == StepKind.UOM:
            if (hit := await uom_id(step.values["name"])) is not None:
                step.status, step.odoo_id = Status.EXISTS, hit
            else:
                base = None
                for candidate in STOCK_UOM_NAMES[step.values["base"]]:
                    if (base := await uom_id(candidate)) is not None:
                        break
                [step.odoo_id] = await odoo.call(
                    "uom.uom",
                    "create",
                    vals_list=[
                        {
                            "name": step.values["name"],
                            "relative_factor": step.values["relative_factor"],
                            "relative_uom_id": base,
                        }
                    ],
                )
        elif step.kind == StepKind.VENDOR:
            if (hit := await vendor_id(step.values["name"])) is not None:
                step.status, step.odoo_id = Status.EXISTS, hit
            else:
                [step.odoo_id] = await odoo.call("res.partner", "create", vals_list=[step.values])
        elif step.kind == StepKind.MATERIAL:
            if (tmpl := await template(step.sku)) is not None:
                step.status, step.odoo_id = Status.EXISTS, tmpl["id"]
            else:
                [step.odoo_id] = await odoo.call(
                    "product.template", "create", vals_list=[step.values]
                )
                await _note(odoo, step.odoo_id, note)
        elif step.kind == StepKind.MATERIAL_PRICE:
            tmpl = await template(step.sku)
            partner = await vendor_id(step.values["vendor"])
            if tmpl is None or partner is None:
                step.status, step.note = Status.QUESTION, "material or vendor missing in Odoo"
            else:
                found = await odoo.search_read(
                    "product.supplierinfo",
                    [["partner_id", "=", partner], ["product_tmpl_id", "=", tmpl["id"]]],
                    ["id"],
                    limit=1,
                )
                if found:
                    step.status, step.odoo_id = Status.EXISTS, found[0]["id"]
                else:
                    values: dict[str, Any] = {
                        "partner_id": partner,
                        "product_tmpl_id": tmpl["id"],
                        "product_code": step.values["product_code"],
                        "price": step.values["price"],
                        "min_qty": 0.0,
                    }
                    field = _pick(price_fields, "product_uom_id", "product_uom")
                    unit = await uom_id(step.values["uom"])
                    if field and unit:
                        values[field] = unit
                    [step.odoo_id] = await odoo.call(
                        "product.supplierinfo", "create", vals_list=[values]
                    )
        elif step.kind == StepKind.MATERIAL_PO:
            partner = await vendor_id(step.values["vendor"])
            found = (
                await odoo.search_read(
                    "purchase.order",
                    [["partner_id", "=", partner], ["partner_ref", "=", step.sku]],
                    ["id"],
                    limit=1,
                )
                if partner
                else []
            )
            if partner is None:
                step.status, step.note = Status.QUESTION, "vendor missing in Odoo"
            elif found:
                step.status, step.odoo_id = Status.EXISTS, found[0]["id"]
            else:
                uom_field = _pick(line_fields, "product_uom_id", "product_uom")
                lines = []
                for line in step.values["lines"]:
                    tmpl = await template(line["material"])
                    if tmpl is None:
                        continue
                    vals: dict[str, Any] = {
                        "product_id": m2o_id(tmpl["product_variant_id"]),
                        "product_qty": line["qty"],
                        "price_unit": line["price"],
                    }
                    unit = await uom_id(line["uom"])
                    if uom_field and unit:
                        vals[uom_field] = unit
                    lines.append([0, 0, vals])
                po: dict[str, Any] = {
                    "partner_id": partner,
                    "partner_ref": step.sku,
                    "picking_type_id": step.values["picking_type_id"],
                    "order_line": lines,
                }
                if "dest_address_id" in po_fields:
                    po["dest_address_id"] = step.values["factory_id"]
                [step.odoo_id] = await odoo.call("purchase.order", "create", vals_list=[po])
                await odoo.call("purchase.order", "message_post", ids=[step.odoo_id], body=note)
        elif step.kind == StepKind.PART_PRICE:
            tmpl = await template(step.sku)
            assert tmpl is not None
            found = await odoo.search_read(
                "product.supplierinfo",
                [
                    ["product_tmpl_id", "=", tmpl["id"]],
                    ["partner_id", "=", step.values["factory_id"]],
                ],
                ["id"],
                limit=1,
            )
            if found:
                step.status, step.odoo_id = Status.EXISTS, found[0]["id"]
            else:
                await odoo.call(
                    "product.template", "write", ids=[tmpl["id"]], vals={"purchase_ok": True}
                )
                [step.odoo_id] = await odoo.call(
                    "product.supplierinfo",
                    "create",
                    vals_list=[
                        {
                            "partner_id": step.values["factory_id"],
                            "product_tmpl_id": tmpl["id"],
                            "price": step.values["price"],
                            "min_qty": 1,
                        }
                    ],
                )
                await _note(odoo, tmpl["id"], f"{note} Bought from the factory: {step.summary}.")
        elif step.kind == StepKind.SUBCONTRACT_BOM:
            tmpl = await template(step.sku)
            assert tmpl is not None
            found = await odoo.search_read(
                "mrp.bom",
                [["product_tmpl_id", "=", tmpl["id"]], ["type", "=", "subcontract"]],
                ["id"],
                limit=1,
            )
            if found:
                step.status, step.odoo_id = Status.EXISTS, found[0]["id"]
            else:
                lines = []
                for code, qty in step.values["lines"]:
                    material = await template(code)
                    if material is None:
                        continue
                    lines.append(
                        [
                            0,
                            0,
                            {
                                "product_id": m2o_id(material["product_variant_id"]),
                                "product_qty": qty,
                            },
                        ]
                    )
                [step.odoo_id] = await odoo.call(
                    "mrp.bom",
                    "create",
                    vals_list=[
                        {
                            "product_tmpl_id": tmpl["id"],
                            "type": "subcontract",
                            "product_qty": 1.0,
                            "subcontractor_ids": [[6, 0, [step.values["factory_id"]]]],
                            "bom_line_ids": lines,
                        }
                    ],
                )
                await _note(odoo, tmpl["id"], f"{note} Added subcontracting BoM: {step.summary}.")
        done.append(step)
    return done


async def _note(odoo: Odoo, template_id: int | None, body: str) -> None:
    if template_id:
        await odoo.call("product.template", "message_post", ids=[template_id], body=body)
