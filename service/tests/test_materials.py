"""Materials Mansa bought for PMA order 3: units, checking the matches, cost, sheet, Odoo.

The documents and the matching in the fixture are what Pablo read from the
real consumption list, Haining Shangsheng's proforma (Hreinn Caramel) and
Elmo's invoice (Elmonordic leather), before Gabriel answered any question.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from mansa_agents.claude.materials import ChargeMatch, MaterialMatching
from mansa_agents.claude.schemas import PurchaseOrderExtraction
from mansa_agents.purchasing.materials import (
    DEFAULT_WIDTH_M,
    OrderProduct,
    docs_from_state,
    materials_card,
    parse_width,
    review_materials,
    to_stock,
    unit_of,
)
from mansa_agents.purchasing.materials_odoo import apply_materials, plan_materials, roll_uom_name
from mansa_agents.purchasing.materials_sheet import find_supplier, new_rows, sheet_changes
from mansa_agents.purchasing.odoo_upload import Status, StepKind
from mansa_agents.purchasing.purchasing_sheet import Supplier
from mansa_agents.purchasing.sheet_check import document_lines, rows_from_values

from .fake_odoo import FakeOdoo

FIXTURES = Path(__file__).parent / "fixtures" / "pma_order_3"
STOOL = "otto-abbe-crvr-oak-hrnn-crml"
LOUNGE = "lchr-abbe-crvr-oak-hrnn-crml"
PINK = "lchr-shibuya-stl-brwn-lthr-nord-pink"


def order() -> tuple[list[OrderProduct], list]:  # type: ignore[type-arg]
    sheet = json.loads((FIXTURES / "sheet_rows.json").read_text())["products"]
    rows = rows_from_values(sheet["header"], sheet["rows"])
    pi = PurchaseOrderExtraction.model_validate_json(
        (FIXTURES / "proforma_invoice.json").read_text()
    )
    paired = document_lines(pi, rows)
    products = [
        OrderProduct(
            r.sku,
            r.get("name"),
            r.get("supplier ref"),
            r.get("fabric name"),
            paired[r.sku].text,
            paired[r.sku].quantity or 0.0,
            float(r.get("factory cost").replace("$", "").replace(",", "")),
        )
        for r in rows
        if r.sku in paired
    ]
    return products, rows


def fixture() -> tuple[list, MaterialMatching]:  # type: ignore[type-arg]
    data = json.loads((FIXTURES / "materials.json").read_text())
    return docs_from_state(data["docs"]), MaterialMatching.model_validate(data["matching"])


# Units -------------------------------------------------------------------------------


def test_units() -> None:
    assert unit_of("MTRS") == "m" and unit_of("M2") == "m2" and unit_of("SQF") == "sqf"
    assert unit_of("sq. ft") == "sqf" and unit_of("boxes") is None
    assert parse_width("140cm") == 1.4 and parse_width("1,45 m") == 1.45
    assert parse_width('55"') == pytest.approx(1.397) and parse_width("abc") is None
    # A metre of a 1.40 m roll is 1.40 m²; leather in m² becomes ft².
    assert to_stock(10, "m", "fabric", 1.4) == pytest.approx(14.0)
    assert to_stock(1, "m2", "leather", 1.4) == pytest.approx(10.7639)
    assert to_stock(5, "sqf", "leather", 1.4) == 5
    assert to_stock(5, "m", "leather", 1.4) is None  # leather is never sold by the roll metre


# Cost --------------------------------------------------------------------------------


def test_order_3_costs_from_the_real_documents() -> None:
    docs, matching = fixture()
    products, _ = order()
    review = review_materials(matching, docs, products, factory="S4")
    materials = {m.sku: m for m in review.materials}

    hreinn = materials["hrnn-crml"]
    assert hreinn.width_assumed and hreinn.width_m == DEFAULT_WIDTH_M
    assert hreinn.bought == pytest.approx(40.5 * 1.4)  # two lines of the Haining PI
    # Each product its own consumption: the stool 1.1 m, the lounge chair 4.51 m.
    assert hreinn.per_piece[STOOL] == pytest.approx(1.1 * 1.4)
    assert hreinn.per_piece[LOUNGE] == pytest.approx(4.51 * 1.4)
    landed = review.costing.fabrics["hrnn-crml"].landed_per_unit
    assert landed == pytest.approx(526.9 / 56.7, abs=0.001)  # no freight or duties yet
    assert review.costing.cost_of(LOUNGE) == pytest.approx(58.68, abs=0.01)
    assert review.costing.leftover["hrnn-crml"] == pytest.approx(
        56.7 - 6 * (1.54 + 6.314), abs=0.01
    )

    # Elmo: m² at the net price, freight on the invoice spread over both hides.
    pink = review.costing.fabrics["lthr-nord-pink"]
    assert pink.unit_price == pytest.approx(58.4 / 10.7639, abs=0.0001)
    assert pink.shipping_per_unit == pytest.approx(410 / ((9.5 + 9.45) * 10.7639), abs=0.0001)
    assert review.product_cost(PINK) == pytest.approx(215.30 + 44 * pink.landed_per_unit, abs=0.01)

    # The QBH and JBL fabrics have no invoice yet: held, not guessed.
    assert "tllro-rst: no invoice for it yet." in review.problems
    assert any("roll width" in q for q in review.questions)


def test_leftover_can_be_charged_to_the_products() -> None:
    docs, matching = fixture()
    products, _ = order()
    plain = review_materials(matching, docs, products, factory="S4")
    spread = review_materials(matching, docs, products, factory="S4", absorb_leftover={"hrnn-crml"})
    used = 6 * (1.54 + 6.314)
    ratio = 56.7 / used
    assert spread.costing.cost_of(LOUNGE) == pytest.approx(
        plain.costing.cost_of(LOUNGE) * ratio, abs=0.02
    )
    assert spread.costing.cost_of(PINK) == plain.costing.cost_of(PINK)
    card = materials_card(spread, {"hrnn-crml"})
    row = next(m for m in card["materials"] if m["sku"] == "hrnn-crml")
    assert row["absorb"] is True and row["leftover"] > 0


def test_bad_links_are_problems_not_costs() -> None:
    docs, matching = fixture()
    products, _ = order()
    bad = matching.model_copy(deep=True)
    hreinn = next(m for m in bad.materials if m.material_sku == "hrnn-crml")
    hreinn.invoice_lines.append("CZ26-0928#7")  # no such line
    pink = next(m for m in bad.materials if m.material_sku == "lthr-nord-pink")
    pink.invoice_lines.append("2026036385#1")  # already the yellow's
    review = review_materials(bad, docs, products, factory="S4")
    assert any("CZ26-0928#7 is not in the documents" in p for p in review.problems)
    assert any(p.startswith("2026036385#1 is linked to both") for p in review.problems)


def test_charges_bill_is_spread_over_the_invoices_it_covers() -> None:
    _, matching = fixture()
    products, _ = order()
    data = json.loads((FIXTURES / "materials.json").read_text())
    data["docs"].append(
        {
            "filename": "duties.pdf",
            "document": {
                "kind": "duties",
                "vendor": "Customs",
                "number": "D-1",
                "date": None,
                "currency": "USD",
                "ship_to": None,
                "refers_to": ["CZ26-0928"],
                "lines": [],
                "charges": [{"kind": "duties", "description": "import duty", "amount": 52.69}],
                "consumption": [],
                "total": 52.69,
                "notes": [],
            },
        }
    )
    docs = docs_from_state(data["docs"])
    covered = matching.model_copy(deep=True)
    covered.charges = [ChargeMatch(document="D-1", applies_to=["CZ26-0928"])]
    review = review_materials(covered, docs, products, factory="S4")
    hreinn = review.costing.fabrics["hrnn-crml"]
    assert hreinn.charges_per_unit == pytest.approx(52.69 / 56.7, abs=0.001)  # 10% of value
    assert review.costing.fabrics["lthr-nord-pink"].charges_per_unit < 0.01


# Sheet -------------------------------------------------------------------------------


def test_sheet_changes_add_vendors_materials_and_product_costs() -> None:
    docs, matching = fixture()
    products, rows = order()
    review = review_materials(matching, docs, products, factory="S4")
    suppliers = {
        "S4": Supplier("S4", "PMA", "PMA INDUSTRIER"),
        "SM1": Supplier("SM1", "Texstyle", "Texstyle Aps"),
    }
    fixes, vendors = sheet_changes(
        review.materials, review.costing, rows, [{"sku": "lthr-bruno-brwn"}], suppliers
    )
    new_suppliers = [f for f in fixes if f.rule == "new_supplier_row"]
    assert [f.sku for f in new_suppliers] == ["SM2", "SM3"]
    # Rows written later look their supplier up by name: right whichever were ticked.
    elmo = next(f for f in new_suppliers if "Elmo" in (f.proposed or ""))
    pink_row = next(f for f in fixes if f.sku == "lthr-nord-pink")
    _, rows_out = new_rows([elmo, pink_row], vendors, suppliers)
    assert rows_out[0]["Supplier"] == elmo.sku
    _, without = new_rows([pink_row], vendors, suppliers)
    assert without[0]["Supplier"] == ""  # its supplier row wasn't ticked
    uph = {f.sku: f.proposed for f in fixes if f.rule == "new_upholstery_row"}
    assert uph["hrnn-crml"].startswith("hrnn-crml | SM")
    assert "tllro-rst" in uph  # known material without invoice still gets its row
    lounge = {f.column: f.proposed for f in fixes if f.sku == LOUNGE}
    assert lounge["Product Cost"] == f"${248.60 + review.costing.cost_of(LOUNGE):,.2f}"
    # In the sheet's units: roll metres and cost per metre, not m².
    per_m2 = review.costing.fabrics["hrnn-crml"].landed_per_unit
    assert lounge.get("fabric amount", "4.51") == "4.51"  # the sheet already has 4.51 m
    assert lounge["fabric cost"] == f"${per_m2 * 1.4:,.2f}"
    pink = {f.column: f.proposed for f in fixes if f.sku == PINK}
    assert pink.get("fabric amount", "44") == "44"  # leather stays in ft²


# Odoo --------------------------------------------------------------------------------


def staging_with_products() -> FakeOdoo:
    odoo = FakeOdoo()
    pma = odoo.add("res.partner", name="PMA INDUSTRIER VIET NAM CO.,LTD", supplier_rank=12)
    odoo.add("res.partner", name="Elmo Sweden AB", supplier_rank=0, is_company=True)
    m2 = odoo.add("uom.uom", name="m²", relative_factor=1.0, relative_uom_id=False)
    odoo.add("uom.uom", name="ft²", relative_factor=0.092903, relative_uom_id=[m2, "m²"])
    odoo.add("product.category", name="Upholstery")
    odoo.add("stock.picking.type", name="Dropship", code="dropship")
    for sku, cost in ((STOOL, 127.95), (LOUNGE, 248.60), (PINK, 215.30)):
        tmpl = odoo.add("product.template", default_code=sku, standard_price=cost)
        odoo.records["mail.message"].append(
            {
                "id": 9000 + tmpl,
                "model": "product.template",
                "res_id": tmpl,
                "body": "Created by Pablo",
            }
        )
    assert pma
    return odoo


async def test_odoo_plan_and_apply_for_the_materials() -> None:
    docs, matching = fixture()
    products, _ = order()
    review = review_materials(matching, docs, products, factory="S4")
    odoo = staging_with_products()
    plan = await plan_materials(odoo, review, factory_vendor="PMA INDUSTRIER")
    assert odoo.creates == []

    steps = {(s.kind, s.sku): s for s in plan.steps}
    roll = roll_uom_name(1.4)
    assert steps[(StepKind.UOM, roll)].status == Status.CREATE
    assert steps[(StepKind.UOM, roll)].values["relative_factor"] == 1.4
    # m² and ft² share a root in Odoo, so leather needs no unit of its own.
    assert not any(s.kind == StepKind.UOM and "leather" in s.sku for s in plan.steps)
    assert steps[(StepKind.VENDOR, "Elmo Sweden AB")].status == Status.EXISTS
    assert steps[(StepKind.MATERIAL, "hrnn-crml")].status == Status.CREATE
    assert steps[(StepKind.MATERIAL_PO, "CZ26-0928")].status == Status.CREATE
    assert steps[(StepKind.SUBCONTRACT_BOM, LOUNGE)].status == Status.CREATE
    cost = steps[(StepKind.PRODUCT_COST, LOUNGE)]
    assert cost.status == Status.UPDATE
    assert cost.changes["standard_price"] == review.product_cost(LOUNGE)
    assert any("tllro-rst" in q for q in plan.questions)  # waits for its invoice

    done = await apply_materials(odoo, plan, run_id="r1")
    assert not [s for s in done if s.status == Status.QUESTION]
    po = next(r for r in odoo.records["purchase.order"] if r["partner_ref"] == "CZ26-0928")
    assert po["picking_type_id"] and po["dest_address_id"]  # straight to PMA
    roll_id = next(r["id"] for r in odoo.records["uom.uom"] if r["name"] == roll)
    assert {line[2]["product_uom_id"] for line in po["order_line"]} == {roll_id}
    assert sum(line[2]["product_qty"] for line in po["order_line"]) == pytest.approx(40.5)
    bom = next(
        r
        for r in odoo.records["mrp.bom"]
        if r["type"] == "subcontract"
        and r["bom_line_ids"][0][2]["product_qty"] == pytest.approx(6.314)
    )
    pma = next(r["id"] for r in odoo.records["res.partner"] if r["name"].startswith("PMA"))
    assert bom["subcontractor_ids"] == [[6, 0, [pma]]]
    lounge = next(r for r in odoo.records["product.template"] if r.get("default_code") == LOUNGE)
    assert lounge["standard_price"] == review.product_cost(LOUNGE)

    # Planned again: everything exists, nothing to write.
    again = await plan_materials(odoo, review, factory_vendor="PMA INDUSTRIER")
    assert again.by_status(Status.CREATE) == [] and again.by_status(Status.UPDATE) == []


def test_chinese_units() -> None:
    assert unit_of("米") == "m" and unit_of("码") == "yd"
    assert unit_of("平方米") == "m2" and unit_of("平方英尺") == "sqf"


def test_without_the_factory_list_the_sheet_fabric_amount_is_used() -> None:
    docs, matching = fixture()
    products, rows = order()
    amounts = {r.sku: float(r.get("fabric amount") or 0) or None for r in rows}
    products = [replace(p, fabric_amount=amounts.get(p.sku)) for p in products]
    no_list = [d for d in docs if d.document.kind != "consumption"]
    unlinked = matching.model_copy(deep=True)
    for m in unlinked.materials:
        for use in m.uses:
            use.consumption_line = None
    review = review_materials(unlinked, no_list, products, factory="S4")
    hreinn = next(m for m in review.materials if m.sku == "hrnn-crml")
    # Fabric: the sheet's 4.51 is roll metres, as on PMA's list.
    assert hreinn.per_piece[LOUNGE] == pytest.approx(4.51 * 1.4)
    assert "Mansa Purchasing, fabric amount" in hreinn.consumption_text[LOUNGE]
    # Leather: the sheet's 2.75 is metres of fabric, so Pablo asks for ft².
    pink = next(m for m in review.materials if m.sku == "lthr-nord-pink")
    assert PINK not in pink.per_piece
    assert any(
        q.startswith(f"How many ft² of {pink.name} does one {PINK} use?") for q in review.questions
    )
    # Once Gabriel's answer reaches the matching as a unit, it is used.
    told = unlinked.model_copy(deep=True)
    for m in told.materials:
        for use in m.uses:
            if use.sku == PINK:
                use.sheet_unit = "sqf"
    answered = review_materials(told, no_list, products, factory="S4")
    pink = next(m for m in answered.materials if m.sku == "lthr-nord-pink")
    assert pink.per_piece[PINK] == pytest.approx(2.75)


def test_answers_become_notes() -> None:
    from mansa_agents.purchasing.materials_chat import answer_notes

    notes = answer_notes(
        [
            {"question": "Is it 1.40 m?", "answer": "yes", "comment": ""},
            {"question": "Is 307 Haolun?", "answer": "no", "comment": "it is Qianbaihui"},
            {"question": "What is the date?", "answer": None, "comment": "2026-10-20"},
            {"question": "Skipped?", "answer": None, "comment": "  "},
        ]
    )
    assert notes == [
        "Q: Is it 1.40 m? A: Yes.",
        "Q: Is 307 Haolun? A: No. it is Qianbaihui",
        "Q: What is the date? A: 2026-10-20",
    ]


def test_a_small_shortage_is_spread_over_what_was_sent() -> None:
    from mansa_agents.purchasing.materials import fit_to_what_was_sent

    docs, matching = fixture()
    products, _ = order()
    quantity = {p.sku: p.quantity for p in products}
    review = review_materials(matching, docs, products, factory="S4")
    hreinn = next(m for m in review.materials if m.sku == "hrnn-crml")
    # The stool's use raised so the order needs 1% more than the 56.7 m² sent.
    sent = hreinn.bought
    hreinn.per_piece[STOOL] = (sent * 1.01 - 6 * hreinn.per_piece[LOUNGE]) / 6
    questions: list[str] = []
    _, absorbed = fit_to_what_was_sent([hreinn], quantity, (), questions)
    assert questions == [] and absorbed == {"hrnn-crml"}
    used = sum(per * quantity[sku] for sku, per in hreinn.per_piece.items())
    assert used == pytest.approx(sent)
    assert "scaled by" in hreinn.consumption_text[STOOL]


def test_a_large_shortage_is_asked_until_gabriel_says_all_was_used() -> None:
    from mansa_agents.purchasing.materials import fit_to_what_was_sent

    docs, matching = fixture()
    products, _ = order()
    quantity = {p.sku: p.quantity for p in products}
    quantity[LOUNGE] = 8  # two more chairs than the fabric bought allows
    review = review_materials(matching, docs, products, factory="S4")
    hreinn = next(m for m in review.materials if m.sku == "hrnn-crml")
    before = dict(hreinn.per_piece)
    questions: list[str] = []
    _, absorbed = fit_to_what_was_sent([hreinn], quantity, (), questions)
    assert absorbed == set() and hreinn.per_piece == before
    assert questions[0].endswith("Did the factory make every piece with what it received?")

    hreinn.all_used = True
    _, absorbed = fit_to_what_was_sent([hreinn], quantity, (), [])
    assert absorbed == {"hrnn-crml"}
    used = sum(per * quantity[sku] for sku, per in hreinn.per_piece.items())
    assert used == pytest.approx(hreinn.bought)


def test_all_used_with_leftover_charges_the_leftover() -> None:
    docs, matching = fixture()
    products, _ = order()
    told = matching.model_copy(deep=True)
    next(m for m in told.materials if m.material_sku == "hrnn-crml").all_used = True
    plain = review_materials(matching, docs, products, factory="S4")
    review = review_materials(told, docs, products, factory="S4")
    assert "hrnn-crml" in review.absorbed
    assert review.costing.cost_of(LOUNGE) > plain.costing.cost_of(LOUNGE)
    row = next(m for m in materials_card(review, set())["materials"] if m["sku"] == "hrnn-crml")
    assert row["absorb"] and row["all_used"]


def test_suppliers_are_found_by_name_chinese_included() -> None:
    suppliers = {
        "SM2": Supplier("SM2", "海宁市千百荟织造有限公司", "海宁市千百荟织造有限公司"),
        "SM3": Supplier("SM3", "Elmo Sweden AB", "Elmo Sweden AB"),
        "SM4": Supplier(
            "SM4", "HAINING SHANGSHENG", "HAINING SHANGSHENG TEXTILE FOREIGN TRADE CO. LTD."
        ),
        "SM5": Supplier(
            "SM5", "HAINING JINBAILI TEXTILE CO.,LTD.", "HAINING JINBAILI TEXTILE CO.,LTD."
        ),
    }
    assert find_supplier("海宁市千百荟织造有限公司", suppliers).id == "SM2"  # type: ignore[union-attr]
    assert find_supplier("ELMO SWEDEN AB", suppliers).id == "SM3"  # type: ignore[union-attr]
    assert find_supplier("Haining Jinbaili Textile Co., Ltd", suppliers).id == "SM5"  # type: ignore[union-attr]
    assert find_supplier("HAINING SHANGSHENG TEXTILE", suppliers).id == "SM4"  # type: ignore[union-attr]
    assert find_supplier("Haining Weaving", suppliers) is None  # one shared word is not enough
    assert find_supplier(None, suppliers) is None


def test_upholstery_rows_are_checked_against_the_invoices() -> None:
    from mansa_agents.purchasing.materials_sheet import upholstery_fixes

    docs, matching = fixture()
    products, _ = order()
    review = review_materials(matching, docs, products, factory="S4")
    suppliers = {
        "SM3": Supplier("SM3", "Elmo Sweden AB", "Elmo Sweden AB"),
        "SM4": Supplier(
            "SM4", "HAINING SHANGSHENG", "HAINING SHANGSHENG TEXTILE FOREIGN TRADE CO. LTD."
        ),
        "SM5": Supplier("SM5", "HAINING JINBAILI", "HAINING JINBAILI TEXTILE CO.,LTD."),
    }
    upholstery = [
        # As the sheet had them: Elmo's leather filed under Jinbaili, no type.
        {
            "_row": "60",
            "sku": "lthr-nord-pink",
            "Supplier": "SM5",
            "Supplier Ref": "Elmonordic 46055",
            "type": "",
        },
        {
            "_row": "61",
            "sku": "hrnn-crml",
            "Supplier": "SM4",
            "Supplier Ref": "6032-01",
            "type": "fabric",
        },
        {"_row": "62", "sku": "slra-dgrn", "Supplier": "S99", "Supplier Ref": "", "type": "fabric"},
    ]
    fixes = upholstery_fixes(review.materials, upholstery, suppliers)
    by = {(f.sku, f.column): f for f in fixes}
    pink = by[("lthr-nord-pink", "Supplier")]
    assert (pink.current, pink.proposed, pink.row, pink.tab) == ("SM5", "SM3", 60, "upholstery")
    assert "SM5 (HAINING JINBAILI TEXTILE CO.,LTD.)" in pink.reason
    assert by[("lthr-nord-pink", "type")].proposed == "leather"
    # As matched here the pink is 44036: proposed, unticked in the app, reason given.
    ref = by[("lthr-nord-pink", "Supplier Ref")]
    assert (ref.current, ref.proposed) == ("Elmonordic 46055", "ELMONORDIC 44036")
    # The fixture's Hreinn is Haining Shangsheng's 6032-1#: same supplier, same code.
    assert ("hrnn-crml", "Supplier") not in by and ("hrnn-crml", "Supplier Ref") not in by
    unknown = by[("slra-dgrn", "Supplier")]
    assert unknown.proposed is None and "S99 is not in the suppliers tab" in unknown.reason


async def test_go_on_with_the_sheet_list_open_points_at_its_buttons() -> None:
    from mansa_agents.purchasing import materials_chat

    state = {"stage": "materials_sheet", "materials": {"docs": [], "notes": [], "absorb": []}}
    messages = [
        {
            "from": "agent",
            "text": "First the purchasing sheet",
            "card": {"type": "fixes", "open": True},
        }
    ]
    said = await materials_chat.retry(state, None, messages)  # type: ignore[arg-type]
    assert len(said) == 1 and said[0]["card"] is None
    assert "press Apply" in said[0]["text"]


async def test_a_kit_is_bought_as_its_parts_with_the_material_on_them() -> None:
    """Odoo won't subcontract a kit's parts when the kit itself is received, so the
    parts are bought from the factory: price and material by share."""
    from mansa_agents.purchasing.catalog import KitPart

    docs, matching = fixture()
    products, _ = order()
    review = review_materials(matching, docs, products, factory="S4")
    odoo = staging_with_products()
    lounge = next(r for r in odoo.records["product.template"] if r["default_code"] == LOUNGE)
    odoo.add("mrp.bom", product_tmpl_id=[lounge["id"], LOUNGE], type="phantom")
    base, back = f"{LOUNGE}-base", f"{LOUNGE}-back"
    for part in (base, back):
        tmpl = odoo.add(
            "product.template", default_code=part, standard_price=124.30, purchase_ok=False
        )
        odoo.records["mail.message"].append(
            {
                "id": 9500 + tmpl,
                "model": "product.template",
                "res_id": tmpl,
                "body": "Created by Pablo",
            }
        )
    parts = [
        KitPart(LOUNGE, "box 1", base, None, "Lounge base", None, 1),
        KitPart(LOUNGE, "box 2", back, None, "Lounge back", None, 1),
    ]
    per_piece = next(m for m in review.materials if m.sku == "hrnn-crml").per_piece[LOUNGE]
    material = review.costing.cost_of(LOUNGE)

    # No fabric share in the sheet: the fabric is split like the price, half each.
    plan = await plan_materials(odoo, review, factory_vendor="PMA INDUSTRIER", parts=parts)
    steps = {(s.kind, s.sku): s for s in plan.steps}
    assert (StepKind.SUBCONTRACT_BOM, LOUNGE) not in steps  # the kit itself: no
    assert steps[(StepKind.PART_PRICE, back)].values["price"] == 124.30  # 248.60 / 2
    assert steps[(StepKind.SUBCONTRACT_BOM, base)].values["lines"] == [
        ["hrnn-crml", round(per_piece / 2, 4)]
    ]
    cost = steps[(StepKind.PRODUCT_COST, back)]
    assert cost.status == Status.UPDATE
    assert cost.changes["standard_price"] == round(124.30 + material / 2, 2)

    # Only the headboard is upholstered: the fabric share column says so.
    parts[1] = replace(parts[1], fabric_share=1.0)
    plan = await plan_materials(odoo, review, factory_vendor="PMA INDUSTRIER", parts=parts)
    steps = {(s.kind, s.sku): s for s in plan.steps}
    assert (StepKind.SUBCONTRACT_BOM, base) not in steps
    assert steps[(StepKind.SUBCONTRACT_BOM, back)].values["lines"] == [
        ["hrnn-crml", round(per_piece, 4)]
    ]
    assert steps[(StepKind.PRODUCT_COST, base)].status == Status.EXISTS  # stays 124.30
    assert steps[(StepKind.PRODUCT_COST, back)].changes["standard_price"] == round(
        124.30 + material, 2
    )

    await apply_materials(odoo, plan, run_id="r1")
    back_record = next(r for r in odoo.records["product.template"] if r["default_code"] == back)
    assert back_record["purchase_ok"] is True
    info = [
        r for r in odoo.records["product.supplierinfo"] if r["product_tmpl_id"] == back_record["id"]
    ]
    assert [i["price"] for i in info] == [124.30]
    assert any(
        b["type"] == "subcontract" and b["product_tmpl_id"] == back_record["id"]
        for b in odoo.records["mrp.bom"]
    )


def test_fabric_share_column() -> None:
    from mansa_agents.purchasing.catalog import parts_from_rows

    header = ["kit sku", "box name", "part sku", "Name", "qty per kit", "fabric share"]
    rows = [
        ["bed", "box 1", "bed-base", "Base", "1", ""],
        ["bed", "box 2", "bed-back", "Back", "1", "1"],
        ["sofa", "box 1", "sofa-a", "A", "1", "60%"],
        ["sofa", "box 2", "sofa-b", "B", "1", "0.4"],
    ]
    shares = {p.part_sku: p.fabric_share for p in parts_from_rows(header, rows)}
    assert shares == {"bed-base": None, "bed-back": 1.0, "sofa-a": 0.6, "sofa-b": 0.4}
