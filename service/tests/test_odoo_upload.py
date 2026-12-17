"""Uploading PMA order 3 from the purchasing sheet into a fake Odoo."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from mansa_agents.purchasing.catalog import (
    CatalogProduct,
    KitPart,
    parts_from_rows,
    products_from_rows,
)
from mansa_agents.purchasing.odoo_upload import Status, StepKind, apply_plan, plan_upload

from .fake_odoo import FakeOdoo

FIXTURE = Path(__file__).parent / "fixtures" / "pma_order_3" / "sheet_rows.json"
CABO_TREC = "lchr-cabo-walnut-tccia-wh-brwn"
CABO_LTHR = "lchr-cabo-walnut-lthr-nbbia-tan"
STOOL = "stool-heritage-counter-oak-ppr-cord"
HOLD = {
    f"{CABO_TREC}:vendor_price": "PI prices for the two Cabo finishes look crossed: ask PMA",
    f"{CABO_LTHR}:vendor_price": "PI prices for the two Cabo finishes look crossed: ask PMA",
    f"{STOOL}:packaging": "sheet says 2 per carton, the container list says 1",
}


def sheet() -> tuple[list[CatalogProduct], list[KitPart]]:
    data = json.loads(FIXTURE.read_text())
    return (
        products_from_rows(data["products"]["header"], data["products"]["rows"]),
        parts_from_rows(data["multibox"]["header"], data["multibox"]["rows"]),
    )


TYPES = {  # SKU prefix → the Odoo category staging files that kind of product under
    "lchr": "Lounge Chairs",
    "otto": "Ottomans",
    "dchr": "Dining Chair",
    "stool": "Bar & Counter Stools",
    "nstd": "Nightstand",
    "stbl": "Side Tables",
    "bed": "Beds",
}


def staging() -> FakeOdoo:
    """A fake shaped like the staging database on 2026-12-17."""
    odoo = FakeOdoo()
    odoo.add("res.partner", name="PMA INDUSTRIER VIET NAM CO.,LTD", supplier_rank=12)
    odoo.add("res.partner", name="Alexandra oppmann", supplier_rank=0)
    odoo.add("res.currency", name="USD")
    units = odoo.add("uom.uom", name="Units", relative_factor=1.0, relative_uom_id=False)
    odoo.add("uom.uom", name="Pack 4.00", relative_factor=4.0, relative_uom_id=[units, "Units"])
    parts = odoo.add("product.category", name="Product Components")
    for prefix, name in TYPES.items():
        categ = odoo.add("product.category", name=name, complete_name=f"All / mansa / {name}")
        for i in range(3):  # products already there, which teach where each kind goes
            odoo.add("product.template", default_code=f"{prefix}-old-{i}", categ_id=[categ, name])
    odoo.add(
        "product.template", default_code="bed-old-base", categ_id=[parts, "Product Components"]
    )
    return odoo


VENDOR = "PMA INDUSTRIER"


def kinds(steps: list, status: Status) -> dict[StepKind, int]:  # type: ignore[type-arg]
    counts: dict[StepKind, int] = {}
    for s in steps:
        if s.status == status:
            counts[s.kind] = counts.get(s.kind, 0) + 1
    return counts


def test_sheet_rows_parse() -> None:
    products, parts = sheet()
    assert len(products) == 19 and len(parts) == 4
    chair = next(p for p in products if p.sku == "dchr-heritage-oak-red-ppr-cord")
    assert (chair.factory_cost, chair.items_per_carton, chair.category) == (113.40, 2, "seating")
    bed = next(p for p in products if p.sku == "bed-ciso-oak-queen")
    assert bed.cartons_per_item == 2 and bed.supplier_ref == "PMA940061"


async def test_plan_for_order_3_writes_nothing() -> None:
    odoo = staging()
    products, parts = sheet()
    plan = await plan_upload(odoo, products, parts, vendor_name=VENDOR, hold=HOLD)

    assert odoo.creates == []
    assert plan.questions == []
    assert kinds(plan.steps, Status.CREATE) == {
        StepKind.PRODUCT: 19,
        StepKind.PART: 4,
        StepKind.KIT_BOM: 2,
        StepKind.VENDOR_PRICE: 17,
        StepKind.PACKAGING: 1,
    }
    held = {(s.sku, s.kind) for s in plan.by_status(Status.QUESTION)}
    assert held == {
        (CABO_TREC, StepKind.VENDOR_PRICE),
        (CABO_LTHR, StepKind.VENDOR_PRICE),
        (STOOL, StepKind.PACKAGING),
    }
    part = next(s for s in plan.steps if s.sku == "bed-ciso-back-oak-queen")
    assert part.values["sale_ok"] is False and part.values["standard_price"] == 200.20


async def test_apply_then_apply_again_creates_nothing_twice() -> None:
    odoo = staging()
    products, parts = sheet()
    plan = await plan_upload(odoo, products, parts, vendor_name=VENDOR, hold=HOLD)
    await apply_plan(odoo, plan, run_id="run-1")

    models = [m for m, _ in odoo.creates]
    assert models.count("product.template") == 23
    assert models.count("product.supplierinfo") == 17
    assert models.count("mrp.bom") == 2
    assert models.count("uom.uom") == 1  # "Pack 2.00" did not exist yet
    chair = next(
        r
        for r in odoo.records["product.template"]
        if r.get("default_code") == "dchr-heritage-oak-red-ppr-cord"
    )
    pack = next(r for r in odoo.records["uom.uom"] if r["name"] == "Pack 2.00")
    assert chair["uom_ids"] == [pack["id"]]
    lounge = next(
        r
        for r in odoo.records["product.template"]
        if r.get("default_code") == "lchr-cabo-walnut-lthr-nbbia-tan"
    )
    assert (
        odoo.records["product.category"][1 + list(TYPES).index("lchr")]["id"] == lounge["categ_id"]
    )
    part = next(
        r
        for r in odoo.records["product.template"]
        if r.get("default_code") == "bed-ciso-base-oak-queen"
    )
    assert part["categ_id"] == odoo.records["product.category"][0]["id"]
    bom = next(v for m, v in odoo.creates if m == "mrp.bom")
    assert bom["type"] == "phantom" and len(bom["bom_line_ids"]) == 2
    price = next(
        v
        for m, v in odoo.creates
        if m == "product.supplierinfo" and v["product_code"] == "PMA420125 F3"
    )
    assert price["price"] == 319.30
    assert all("run-1" in body for _, _, body in odoo.notes)

    # The same plan applied again, and a fresh plan from the same rows.
    created = len(odoo.creates)
    await apply_plan(odoo, plan, run_id="run-2")
    again = await plan_upload(odoo, products, parts, vendor_name=VENDOR, hold=HOLD)
    await apply_plan(odoo, again, run_id="run-3")
    assert len(odoo.creates) == created
    assert again.by_status(Status.CREATE) == []


async def test_duplicate_barcode_holds_the_product_and_what_depends_on_it() -> None:
    odoo = staging()
    products, parts = sheet()
    ylw = "lchr-shibuya-stl-brwn-lthr-nord-ylw"
    products = [replace(p, barcode="LCSHSTBRLTNRPN") if p.sku == ylw else p for p in products]
    plan = await plan_upload(odoo, products, parts, vendor_name=VENDOR)
    steps = {(s.sku, s.kind): s for s in plan.steps}
    assert steps[(ylw, StepKind.PRODUCT)].status == Status.QUESTION
    assert "also on lchr-shibuya-stl-brwn-lthr-nord-pink" in steps[(ylw, StepKind.PRODUCT)].note
    assert steps[(ylw, StepKind.VENDOR_PRICE)].status == Status.QUESTION


async def test_barcode_owned_by_another_odoo_product() -> None:
    odoo = staging()
    odoo.add("product.product", default_code="something-else", barcode="STBCRVYOKTL")
    products, parts = sheet()
    plan = await plan_upload(odoo, products, parts, vendor_name=VENDOR)
    step = next(s for s in plan.steps if s.sku == "stbl-curvy-oak-teal")
    assert step.status == Status.QUESTION and "something-else" in step.note


async def test_cartons_must_match_the_multibox_tab() -> None:
    odoo = staging()
    products, parts = sheet()
    products = [
        replace(p, cartons_per_item=3) if p.sku == "bed-ciso-oak-queen" else p for p in products
    ]
    plan = await plan_upload(odoo, products, parts, vendor_name=VENDOR)
    step = next(s for s in plan.steps if s.sku == "bed-ciso-oak-queen")
    assert step.status == Status.QUESTION
    assert "3 cartons per item but 2 boxes" in step.note


@pytest.mark.parametrize("missing", ["vendor", "mrp", "category"])
async def test_what_odoo_lacks_becomes_a_question(missing: str) -> None:
    odoo = staging()
    if missing == "vendor":
        odoo.records["res.partner"].clear()
    if missing == "mrp":
        odoo.models.discard("mrp.bom")
    if missing == "category":  # no beds in Odoo yet to learn from
        odoo.records["product.template"] = [
            r
            for r in odoo.records["product.template"]
            if not r["default_code"].startswith("bed-old-")
        ]
    products, parts = sheet()
    plan = await plan_upload(odoo, products, parts, vendor_name=VENDOR)
    questions = {s.kind for s in plan.by_status(Status.QUESTION)}
    expected = {
        "vendor": {StepKind.VENDOR_PRICE},
        "mrp": {StepKind.KIT_BOM},
        "category": {StepKind.PRODUCT, StepKind.PART, StepKind.KIT_BOM, StepKind.VENDOR_PRICE},
    }[missing]
    assert questions == expected
    assert bool(plan.questions) == (missing == "vendor")
