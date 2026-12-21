"""The purchase order, the shipment and its landed costs, with a fake sheet and Odoo."""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import pytest

from mansa_agents.claude.logistics import CostItem, LogisticsDocument
from mansa_agents.claude.schemas import PurchaseOrderExtraction
from mansa_agents.purchasing import order_chat, shipment_chat
from mansa_agents.purchasing.catalog import KitPart
from mansa_agents.purchasing.odoo_upload import Status
from mansa_agents.purchasing.purchasing_sheet import PurchasingSheet
from mansa_agents.purchasing.reminders import due_reminders
from mansa_agents.purchasing.shipment import (
    CostLine,
    EstimateInputs,
    OrderItem,
    apply_landed_costs,
    apply_purchase_order,
    estimate,
    merge_actuals,
    per_product,
    plan_landed_costs,
    plan_purchase_order,
)

from .fake_odoo import FakeOdoo
from .test_conversations import FakeSheets

PI = Path(__file__).parent / "fixtures" / "pma_order_3" / "proforma_invoice.json"


def test_estimate_puts_duty_on_cif_and_itbms_on_cif_plus_duty() -> None:
    freight = CostLine("freight", "40HC Haiphong–Colón", 3000.0, "quote.pdf", False)
    lines, missing = estimate(
        10000.0,
        [freight],
        EstimateInputs(duty_percent=10, import_tax_percent=7, local_transport=400),
    )
    amounts = {c.cost_type: c.amount_usd for c in lines}
    assert amounts == {
        "freight": 3000.0,
        "duty": 1300.0,
        "import_tax": 1001.0,
        "local_transport": 400.0,
    }
    assert missing == []
    # Without a quote or the rates, Pablo says what's missing rather than guessing.
    _, missing = estimate(10000.0, [], EstimateInputs())
    assert missing == [
        "a freight quotation",
        "the import duty rate",
        "the import tax (ITBMS) rate",
        "local transport",
    ]
    # A rate of 0 is an answer: nothing to add, nothing missing.
    lines, missing = estimate(10000.0, [freight], EstimateInputs(0, 0, 0))
    assert [c.cost_type for c in lines] == ["freight"] and missing == []


def test_bills_replace_estimates_of_their_kind_and_spread_by_value() -> None:
    estimates = [
        CostLine("freight", "quote", 3000.0, "quote.pdf", False),
        CostLine("duty", "10%", 1300.0, "estimate", False),
    ]
    bills = [CostLine("duty", "DAI", 1250.0, "dai.pdf", True)]
    merged = merge_actuals(estimates, bills)
    assert [(c.cost_type, c.amount_usd, c.actual) for c in merged] == [
        ("freight", 3000.0, False),
        ("duty", 1250.0, True),
    ]
    items = [OrderItem("a", "A", 10, 100.0), OrderItem("b", "B", 5, 200.0)]  # 2,000 of goods
    landed = {p.sku: p.landed_unit for p in per_product(items, merged)}
    assert landed == {
        "a": round(100 * (1 + 4250 / 2000), 2),
        "b": round(200 * (1 + 4250 / 2000), 2),
    }


def test_reminders_are_due_once_each_and_only_the_nearest() -> None:
    state: dict[str, Any] = {
        "po": {"name": "P00040", "state": "draft", "created": "2026-12-01"},
        "shipment": {"eta": "2027-01-20", "containers": ["MSKU1234567"]},
    }
    today = dt.date(2027, 1, 14)  # 6 days out: the one-week reminder, not the two-week one
    due = due_reminders(state, today)
    assert [r.key for r in due] == ["draft:P00040", "eta7:2027-01-20"]
    assert "MSKU1234567" in due[1].text and "customs broker" in due[1].text
    state["reminders_sent"] = [r.key for r in due]
    assert due_reminders(state, today) == []
    state["po"]["state"] = "purchase"
    assert [r.key for r in due_reminders(state, dt.date(2027, 1, 20))] == ["eta0:2027-01-20"]
    # Arrived without bills: ask for them five days later.
    state["reminders_sent"].append("eta0:2027-01-20")
    assert [r.key for r in due_reminders(state, dt.date(2027, 1, 25))] == ["bills:2027-01-20"]
    state["actual_costs"] = [{}]
    assert due_reminders(state, dt.date(2027, 1, 25)) == []


def _odoo_with(skus: list[str]) -> FakeOdoo:
    odoo = FakeOdoo()
    odoo.add(
        "res.partner", name="PMA INDUSTRIER VIET NAM CO.,LTD", supplier_rank=1, is_company=True
    )
    odoo.add("res.currency", name="USD", active=True)
    for sku in skus:
        tmpl = odoo.add("product.template", default_code=sku)
        odoo.add("product.product", default_code=sku, product_tmpl_id=[tmpl, sku])
    for name, split in (
        ("International shipping", "by_volume"),
        ("Import Tariff", "by_current_cost_price"),
        ("Import Tax", "by_current_cost_price"),
        ("OTROS COSTOS DE IMPORTACION", "by_quantity"),
        ("Other Costs", False),
    ):
        odoo.add("product.product", name=name, landed_cost_ok=True, split_method_landed_cost=split)
    return odoo


async def test_a_kit_with_subcontracted_parts_is_ordered_as_its_parts() -> None:
    odoo = _odoo_with(["chair", "bed", "bed-base", "bed-back"])
    back = next(r for r in odoo.records["product.template"] if r["default_code"] == "bed-back")
    odoo.add("mrp.bom", product_tmpl_id=[back["id"], "bed-back"], type="subcontract")
    vendor = odoo.records["res.partner"][0]["id"]
    odoo.add("product.supplierinfo", product_tmpl_id=back["id"], partner_id=vendor, price=291.86)
    parts = [
        KitPart("bed", "box 1", "bed-base", None, "Base", None, 1),
        KitPart("bed", "box 2", "bed-back", None, "Headboard", None, 1),
    ]
    plan = await plan_purchase_order(
        odoo,
        vendor_name="PMA INDUSTRIER",
        reference="002433",
        currency="USD",
        items=[OrderItem("chair", "Chair", 4, 100.0), OrderItem("bed", "Bed", 2, 436.80)],
        parts=parts,
        charges=[("Bank fee", 35.0)],
        document_total=1308.60,
    )
    [step] = plan.steps
    assert step.status == Status.CREATE, step.note
    lines = {ln["sku"]: (ln["qty"], ln["price"]) for ln in step.values["lines"]}
    # The headboard at its factory price; the base, with no price of its own, at its share.
    assert lines == {"chair": (4, 100.0), "bed-base": (2, 218.4), "bed-back": (2, 291.86)}
    assert "bed × 2 as its 2 parts" in step.summary
    assert "the document's products come to 1,273.60, the lines to 1,420.52" in step.note

    step = await apply_purchase_order(odoo, plan, run_id="r1")
    [po] = odoo.records["purchase.order"]
    assert po["partner_ref"] == "002433" and po["id"] == step.odoo_id
    notes = [ln for _, _, ln in po["order_line"] if ln.get("display_type") == "line_note"]
    assert notes == [{"display_type": "line_note", "name": "Bank fee: 35.00 USD"}]
    # Planned again, the order is found instead of made twice.
    again = await plan_purchase_order(
        odoo, vendor_name="PMA INDUSTRIER", reference="002433", currency="USD", items=[]
    )
    assert again.steps[0].status == Status.EXISTS


async def test_landed_cost_is_created_then_its_lines_replaced_until_validated() -> None:
    odoo = _odoo_with([])
    po_id = odoo.add("purchase.order", name="P00040", state="purchase")
    receipt = odoo.add(
        "stock.picking",
        name="WH/IN/00100",
        origin="P00040",
        picking_type_code="incoming",
        state="assigned",
    )
    po = {"id": po_id, "name": "P00040"}
    estimates = [
        CostLine("freight", "quote", 3000.0, "quote.pdf", False),
        CostLine("duty", "10% of CIF", 1300.0, "estimate", False),
        CostLine("handling", "your estimate", 150.0, "estimate", False),
    ]
    step = await plan_landed_costs(odoo, po, estimates, actual=False)
    assert step.status == Status.CREATE
    await apply_landed_costs(odoo, step, note="estimate")
    [landed] = odoo.records["stock.landed.cost"]
    assert landed["picking_ids"] == [[6, 0, [receipt]]]
    assert [
        (c[2]["name"], c[2]["price_unit"], c[2]["split_method"]) for c in landed["cost_lines"]
    ] == [
        ("International freight (estimate) · quote.pdf", 3000.0, "by_volume"),
        ("Import duty (estimate) · estimate", 1300.0, "by_current_cost_price"),
        ("Handling and storage (estimate) · estimate", 150.0, "by_quantity"),
    ]

    landed["state"] = "draft"
    actual = merge_actuals(estimates, [CostLine("duty", "DAI", 1250.0, "dai.pdf", True)])
    step = await plan_landed_costs(odoo, po, actual, actual=True)
    assert step.status == Status.UPDATE and step.odoo_id == landed["id"]
    await apply_landed_costs(odoo, step, note="bills")
    assert len(odoo.records["stock.landed.cost"]) == 1
    assert [ln["price_unit"] for ln in landed["cost_lines"]] == [3000.0, 1250.0, 150.0]
    assert "(actual)" in landed["description"]

    landed["state"] = "done"
    step = await plan_landed_costs(odoo, po, actual, actual=True)
    assert step.status == Status.QUESTION and "already validated" in step.note


@pytest.fixture
def setup(monkeypatch: pytest.MonkeyPatch) -> tuple[dict[str, Any], order_chat.Tools, FakeOdoo]:
    """An order whose products are in Odoo, at the purchase order step."""
    sheets = FakeSheets()
    state: dict[str, Any] = {
        "supplier": {"id": "S4", "name": "PMA", "company": "PMA INDUSTRIER"},
        "documents": [
            {
                "filename": "PI.pdf",
                "extraction": PurchaseOrderExtraction.model_validate_json(
                    PI.read_text()
                ).model_dump(mode="json"),
            }
        ],
        "stage": order_chat.Stage.DONE,
    }
    header = sheets.products[0]
    state["order_skus"] = [
        r[0] for r in sheets.products[1:] if r and r[header.index("supplier")] == "S4"
    ]
    odoo = _odoo_with(state["order_skus"])

    async def open_odoo() -> FakeOdoo:
        return odoo

    tools = order_chat.Tools(
        None, "test", PurchasingSheet(sheets, "sheet"), open_odoo, "https://odoo"
    )  # type: ignore[arg-type]
    monkeypatch.setattr(shipment_chat, "file_content", lambda kind, data: b"")
    return state, tools, odoo


def _doc(**values: Any) -> LogisticsDocument:
    base: dict[str, Any] = dict(
        issuer=None,
        reference=None,
        date=None,
        currency="USD",
        order_references=[],
        containers=[],
        container_type=None,
        vessel=None,
        port_of_loading=None,
        port_of_discharge=None,
        etd=None,
        eta=None,
        costs=[],
        total=None,
        notes=[],
    )
    return LogisticsDocument(**{**base, **values})


async def test_from_the_purchase_order_to_the_actual_landed_costs(
    setup: tuple[dict[str, Any], order_chat.Tools, FakeOdoo], monkeypatch: pytest.MonkeyPatch
) -> None:
    state, tools, odoo = setup
    messages: list[dict[str, Any]] = []

    # Products and materials done: Pablo plans the draft purchase order.
    out = await order_chat.on_text(state, "next", tools, messages)
    messages += out
    assert state["stage"] == order_chat.Stage.PURCHASE_ORDER
    assert out[-1]["card"]["action"] == "confirm_po"
    assert out[-1]["card"]["steps"][0]["status"] == "create", out[-1]["card"]["steps"][0]["note"]

    out = await order_chat.on_action(state, messages, {"type": "confirm_po"}, tools)
    messages += out
    [po] = odoo.records["purchase.order"]
    assert state["stage"] == order_chat.Stage.LANDED_ESTIMATE
    assert "Confirm Order" in out[0]["text"]
    assert out[-1]["card"]["type"] == "landed_inputs"

    # The forwarder's quote, then the rates.
    docs = {
        "quote.pdf": _doc(
            kind="freight_quote",
            costs=[
                CostItem(description="O/F 40HC", cost_type="freight", amount=3200, currency=None)
            ],
        ),
        "arrival.pdf": _doc(
            kind="arrival_notice",
            eta="2027-01-20",
            containers=["MSKU1234567"],
            port_of_discharge="Colón",
        ),
        "dai.pdf": _doc(
            kind="invoice",
            date="2027-01-21",
            costs=[CostItem(description="DAI", cost_type="duty", amount=3100, currency=None)],
        ),
    }

    async def read(
        client: Any, *, model: str, kind: str, content: Any, filename: str
    ) -> LogisticsDocument:
        return docs[filename]

    monkeypatch.setattr(shipment_chat, "read_logistics_document", read)
    out = await order_chat.on_files(state, [("quote.pdf", b"%PDF")], tools, messages)
    messages += out
    estimate_card = next(
        m["card"] for m in out if m.get("card") and m["card"]["type"] == "landed_costs"
    )
    assert (
        estimate_card["kind"] == "estimate" and "the import duty rate" in estimate_card["missing"]
    )

    out = await order_chat.on_action(
        state,
        messages,
        {
            "type": "landed_estimate",
            "values": {"duty_percent": 10, "import_tax_percent": 7, "local_transport": 450},
        },
        tools,
    )
    messages += out
    card = next(m["card"] for m in out if m.get("card") and m["card"]["type"] == "landed_costs")
    assert card["missing"] == []
    assert [t["type"] for t in card["by_type"]] == [
        "freight",
        "duty",
        "import_tax",
        "local_transport",
    ]
    assert out[-1]["card"]["action"] == "confirm_landed"

    out = await order_chat.on_action(state, messages, {"type": "confirm_landed"}, tools)
    messages += out
    [landed] = odoo.records["stock.landed.cost"]
    landed["state"] = "draft"
    assert state["stage"] == order_chat.Stage.SHIPMENT
    assert "Don't validate it yet" in out[0]["text"]

    # The arrival notice sets the expected arrival.
    out = await order_chat.on_files(state, [("arrival.pdf", b"%PDF")], tools, messages)
    messages += out
    assert out[-1]["card"]["action"] == "confirm_arrival"
    await order_chat.on_action(state, messages, {"type": "confirm_arrival"}, tools)
    assert ("purchase.order", [po["id"]], {"date_planned": "2027-01-20 12:00:00"}) in odoo.writes

    # The real duty bill replaces the estimate of its kind.
    out = await order_chat.on_files(state, [("dai.pdf", b"%PDF")], tools, messages)
    messages += out
    actual = next(m["card"] for m in out if m.get("card") and m["card"]["type"] == "landed_costs")
    duty = next(t for t in actual["by_type"] if t["type"] == "duty")
    assert duty["amount"] == 3100.0 and duty["estimate"] is not None and duty["estimate"] != 3100.0
    out = await order_chat.on_action(state, messages, {"type": "confirm_landed"}, tools)
    assert len(odoo.records["stock.landed.cost"]) == 1
    assert "Duty" not in out[0]["text"] and "press Validate" in out[0]["text"]
    assert any(ln["price_unit"] == 3100.0 for ln in landed["cost_lines"])
