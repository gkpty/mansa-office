"""Pablo's conversation after the products and materials: the order, its shipment, its costs.

Stages, in order (order_chat.Stage):

* PURCHASE_ORDER: the draft purchase order to the factory, shown as a plan;
  "confirm_po" creates it. Gabriel reviews and confirms it in Odoo himself.
* LANDED_ESTIMATE: the forwarder's freight quotation and the duty rates Gabriel
  gives make an estimate; "confirm_landed" writes it as a draft landed cost.
* SHIPMENT: booking confirmations, bills of lading and arrival notices set
  the expected arrival ("confirm_arrival"), which drives the reminders; the
  real bills replace the estimates ("confirm_landed" again). Gabriel validates
  the receipt and the landed cost in Odoo.

Claude reads the documents (claude/logistics.py); code works out every amount
(shipment.py) and decides each step, as in the rest of Pablo.
"""

from __future__ import annotations

import asyncio
import datetime as dt
import re
import uuid
from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from ..claude.logistics import LogisticsDocument, read_logistics_document
from ..exchange_rates import parse_day
from .intake import file_content, file_kind
from .odoo_upload import Status, UploadPlan
from .purchasing_sheet import Supplier
from .sheet_check import document_lines
from .shipment import (
    CostLine,
    EstimateInputs,
    OrderItem,
    apply_arrival,
    apply_landed_costs,
    apply_purchase_order,
    cost_card,
    document_costs,
    estimate,
    merge_actuals,
    order_record,
    plan_arrival,
    plan_landed_costs,
    plan_purchase_order,
)

if TYPE_CHECKING:
    from .order_chat import Tools


def _chat() -> Any:
    from . import order_chat

    return order_chat


def _link(tools: Tools, model: str, record_id: int) -> str:
    return f"{tools.odoo_url}/web#id={record_id}&model={model}&view_type=form"


# The order's lines -------------------------------------------------------------------------


async def order_items(state: dict[str, Any], tools: Tools) -> list[OrderItem]:
    """The order's products with the quantities and prices of its main document."""
    chat = _chat()
    document = chat.primary_document(state)
    data = await tools.sheet.load()
    supplier = Supplier(**state["supplier"])
    rows = [r for r in data.supplier_rows(supplier.id) if r.sku in set(state["order_skus"])]
    paired = document_lines(document, rows)
    items = []
    for row in rows:
        line = paired.get(row.sku)
        if line and line.quantity and line.unit_price is not None:
            items.append(
                OrderItem(row.sku, row.get("Name") or row.sku, line.quantity, line.unit_price)
            )
    return items


async def _po_plan(state: dict[str, Any], tools: Tools) -> UploadPlan:
    chat = _chat()
    document = chat.primary_document(state)
    supplier = Supplier(**state["supplier"])
    return await plan_purchase_order(
        await tools.odoo(),
        vendor_name=supplier.company or supplier.name,
        reference=document.header.order_reference or supplier.id,
        currency=document.header.currency,
        items=await order_items(state, tools),
        parts=(await tools.sheet.load()).parts,
        charges=[(c.description, c.amount) for c in document.charges],
        document_total=document.header.total,
    )


async def start(state: dict[str, Any], tools: Tools) -> list[dict[str, Any]]:
    """After products and materials: plan the draft purchase order."""
    chat = _chat()
    state["stage"] = chat.Stage.PURCHASE_ORDER
    plan = await _po_plan(state, tools)
    [step] = plan.steps
    if step.status == Status.EXISTS and step.odoo_id:
        return await _after_po(state, tools, step.odoo_id, made=False)
    text = (
        "Next, the purchase order to the factory. I'll create it in Odoo as a draft, with "
        "the proforma invoice's quantities and prices; kits whose parts carry your fabric "
        "are ordered as their parts, so Odoo adds the fabric to their cost when they arrive."
    )
    if step.status == Status.QUESTION:
        text += f" I can't yet: {step.note}."
    elif step.note:
        text += f" Check: {step.note}."
    return [chat.message(text, card=chat.plan_card(plan, action="confirm_po"))]


async def _create_po(
    state: dict[str, Any], messages: list[dict[str, Any]], tools: Tools
) -> list[dict[str, Any]]:
    chat = _chat()
    plan = await _po_plan(state, tools)
    run_id = f"pablo-{uuid.uuid4().hex[:8]}"
    step = await apply_purchase_order(await tools.odoo(), plan, run_id=run_id)
    chat.close_cards(messages, "odoo_plan", run=run_id)
    if step.odoo_id is None:
        return [chat.message(f"I didn't create the purchase order: {step.note}.")]
    return await _after_po(state, tools, step.odoo_id, made=step.status == Status.CREATE)


async def _after_po(
    state: dict[str, Any], tools: Tools, po_id: int, *, made: bool
) -> list[dict[str, Any]]:
    chat = _chat()
    po = await order_record(await tools.odoo(), po_id)
    assert po is not None
    state["po"] = {
        "id": po["id"],
        "name": po["name"],
        "state": po["state"],
        "created": dt.date.today().isoformat(),
    }
    state["stage"] = chat.Stage.LANDED_ESTIMATE
    head = (
        f"Created {po['name']} as a draft ({po['amount_total']:,.2f}): "
        if made
        else f"The order is already in Odoo as {po['name']} ({po['state']}): "
    )
    return [
        chat.message(
            head
            + _link(tools, "purchase.order", po["id"])
            + "\nIn Odoo, you: check its lines and total against the proforma invoice, "
            "then press Confirm Order. Confirming creates the receipt the goods will "
            "arrive on. I'll remind you if it's still a draft in a few days."
        ),
        chat.message(
            "Now the landed costs. Send me the forwarder's freight quotation, and give me "
            "this order's import duty and ITBMS rates and your estimate for local charges. "
            "I'll estimate what each product costs once it's in the warehouse.",
            card=inputs_card(state),
        ),
    ]


# Landed costs: the estimate ------------------------------------------------------------------


def _inputs(state: dict[str, Any]) -> EstimateInputs:
    return EstimateInputs(**state.get("estimate_inputs", {}))


def inputs_card(state: dict[str, Any]) -> dict[str, Any]:
    quoted = {c.cost_type for c in _quoted(state)}
    return {
        "type": "landed_inputs",
        "open": True,
        "values": asdict(_inputs(state)),
        "quoted": sorted(quoted),
    }


def _docs(state: dict[str, Any]) -> list[tuple[str, LogisticsDocument]]:
    return [
        (d["filename"], LogisticsDocument.model_validate(d["doc"]))
        for d in state.get("logistics_docs", [])
    ]


def _quoted(state: dict[str, Any]) -> list[CostLine]:
    return [CostLine(**c) for c in state.get("quoted", [])]


def _actuals(state: dict[str, Any]) -> list[CostLine]:
    return [CostLine(**c) for c in state.get("actual_costs", [])]


def _estimates(state: dict[str, Any]) -> list[CostLine]:
    return [CostLine(**c) for c in state.get("estimates", [])]


async def _read(
    state: dict[str, Any], files: list[tuple[str, bytes]], tools: Tools
) -> tuple[list[tuple[str, LogisticsDocument]], list[str]]:
    """Read the files, convert their amounts, and keep quotes and bills apart."""

    async def one(name: str, data: bytes) -> LogisticsDocument:
        kind = file_kind(name)
        return await read_logistics_document(
            tools.claude,
            model=tools.model,
            kind=kind,
            content=file_content(kind, data),
            filename=name,
        )

    docs = list(
        zip(
            [n for n, _ in files], await asyncio.gather(*(one(n, d) for n, d in files)), strict=True
        )
    )
    problems: list[str] = []
    for name, doc in docs:
        state.setdefault("logistics_docs", []).append(
            {"filename": name, "doc": doc.model_dump(mode="json")}
        )
        lines, trouble = await document_costs(doc, name, tools.rates)
        problems += trouble
        key = "actual_costs" if any(c.actual for c in lines) else "quoted"
        kept = [c for c in state.get(key, []) if c["source"] != name]
        state[key] = kept + [asdict(c) for c in lines]
        _note_shipment(state, doc)
    return docs, problems


def _note_shipment(state: dict[str, Any], doc: LogisticsDocument) -> None:
    ship = state.setdefault("shipment", {})
    for field in ("etd", "eta", "vessel", "port_of_loading", "port_of_discharge", "container_type"):
        if value := getattr(doc, field):
            ship[field] = value
    if doc.containers:
        ship["containers"] = sorted(set(ship.get("containers", [])) | set(doc.containers))


def _describe(docs: list[tuple[str, LogisticsDocument]]) -> list[str]:
    out = []
    for name, doc in docs:
        bits = [doc.kind.replace("_", " ")]
        if doc.issuer:
            bits.append(f"from {doc.issuer}")
        if doc.eta:
            bits.append(f"arriving {doc.eta}")
        if doc.costs:
            bits.append(f"{len(doc.costs)} charge(s)")
        out.append(f"• {name}: " + ", ".join(bits))
        out += [f"  – {n}" for n in doc.notes[:3]]
    return out


async def _po(state: dict[str, Any], tools: Tools) -> dict[str, Any]:
    po = await order_record(await tools.odoo(), state["po"]["id"])
    if po is None:
        raise RuntimeError(f"{state['po']['name']} is no longer in Odoo.")
    state["po"]["state"] = po["state"]
    return po


async def _estimate_reply(state: dict[str, Any], tools: Tools) -> list[dict[str, Any]]:
    chat = _chat()
    items = await order_items(state, tools)
    goods = sum(i.total for i in items)
    lines, missing = estimate(goods, _quoted(state), _inputs(state))
    state["estimates"] = [asdict(c) for c in lines]
    card = cost_card("estimate", items, lines, missing=missing)
    text = (
        f"Estimated landed costs: {card['total']:,.2f} USD on {goods:,.2f} of goods "
        f"({card['percent']}%)."
    )
    out = [chat.message(text, card=card)]
    if missing:
        out.append(
            chat.message(
                "Still missing: " + ", ".join(missing) + ". Fill them in, or write the "
                "estimate to Odoo as it is and add them later.",
                card=inputs_card(state),
            )
        )
    step = await plan_landed_costs(await tools.odoo(), await _po(state, tools), lines, actual=False)
    plan = UploadPlan(None, None, [step])
    out.append(
        chat.message(
            "Shall I put this estimate on the order in Odoo, as a draft landed cost?"
            + (f" I can't yet: {step.note}." if step.status == Status.QUESTION else ""),
            card=chat.plan_card(plan, action="confirm_landed"),
        )
    )
    return out


async def _write_landed(
    state: dict[str, Any], messages: list[dict[str, Any]], tools: Tools
) -> list[dict[str, Any]]:
    chat = _chat()
    actual = bool(state.get("actual_costs"))
    lines = merge_actuals(_estimates(state), _actuals(state)) if actual else _estimates(state)
    odoo = await tools.odoo()
    po = await _po(state, tools)
    step = await plan_landed_costs(odoo, po, lines, actual=actual)
    run_id = f"pablo-{uuid.uuid4().hex[:8]}"
    step = await apply_landed_costs(
        odoo,
        step,
        note=f"Pablo (purchasing agent), run {run_id}: "
        + ("actual costs from the bills" if actual else "estimate")
        + ". "
        + "; ".join(f"{c.label} {c.amount_usd:,.2f} ({c.source})" for c in lines),
    )
    chat.close_cards(messages, "odoo_plan", run=run_id)
    if step.status == Status.QUESTION or step.odoo_id is None:
        return [chat.message(f"I didn't write the landed cost: {step.note}.")]
    state["landed_id"] = step.odoo_id
    first = chat.Stage(state["stage"]) == chat.Stage.LANDED_ESTIMATE
    state["stage"] = chat.Stage.SHIPMENT
    link = _link(tools, "stock.landed.cost", step.odoo_id)
    if actual:
        estimated = {c.cost_type for c in lines if not c.actual}
        text = f"Updated the landed cost with the bills: {link}\n"
        if estimated:
            text += (
                "Still estimates: " + ", ".join(sorted(estimated)) + ". Send me those bills "
                "when they come. "
            )
        text += (
            "In Odoo, you: once the receipt is validated and every bill is in, open the "
            "landed cost, check the amounts and press Validate. Odoo then spreads it over "
            "the products' cost. Record the bills themselves as vendor bills."
        )
        return [chat.message(text)]
    reply = [
        chat.message(
            f"Saved the estimate as a draft landed cost: {link}\n"
            "In Odoo, you: leave it as a draft. Don't validate it yet: I'll replace the "
            "estimates with the real bills after the goods arrive."
        )
    ]
    if first:
        reply.append(
            chat.message(
                "When the forwarder sends the booking confirmation or the bill of lading, "
                "send it to me: I'll set the expected arrival on the order and remind you "
                "before the container reaches the port."
            )
        )
    return reply


# The shipment ------------------------------------------------------------------------------


async def _shipment_reply(
    state: dict[str, Any],
    docs: list[tuple[str, LogisticsDocument]],
    problems: list[str],
    tools: Tools,
) -> list[dict[str, Any]]:
    chat = _chat()
    out = [chat.message("I read:\n" + "\n".join(_describe(docs)))]
    if problems:
        out.append(chat.message("I couldn't convert: " + "; ".join(problems)))
    eta = parse_day(state.get("shipment", {}).get("eta"))
    if eta and state.get("po"):
        step = plan_arrival(await _po(state, tools), eta)
        if step.status == Status.UPDATE:
            out.append(
                chat.message(
                    f"The container is due on {eta}. Shall I set that as the order's expected "
                    "arrival in Odoo? The receipt follows it, and I'll remind you before.",
                    card=chat.plan_card(UploadPlan(None, None, [step]), action="confirm_arrival"),
                )
            )
    names = {n for n, _ in docs}
    if any(c["source"] in names for c in state.get("actual_costs", [])):
        items = await order_items(state, tools)
        lines = merge_actuals(_estimates(state), _actuals(state))
        card = cost_card("actual", items, lines, estimates=_estimates(state))
        step = await plan_landed_costs(
            await tools.odoo(), await _po(state, tools), lines, actual=True
        )
        out.append(
            chat.message(
                f"With the bills so far, the landed costs come to {card['total']:,.2f} USD "
                f"({card['percent']}% of the goods). Kinds not billed yet keep their estimate.",
                card=card,
            )
        )
        out.append(
            chat.message(
                "Shall I update the landed cost in Odoo with these?"
                + (f" I can't: {step.note}." if step.status == Status.QUESTION else ""),
                card=chat.plan_card(UploadPlan(None, None, [step]), action="confirm_landed"),
            )
        )
    elif state.get("stage") == chat.Stage.LANDED_ESTIMATE:
        out += await _estimate_reply(state, tools)
    return out


async def _set_arrival(
    state: dict[str, Any], messages: list[dict[str, Any]], tools: Tools
) -> list[dict[str, Any]]:
    chat = _chat()
    eta = parse_day(state.get("shipment", {}).get("eta"))
    if eta is None:
        return [chat.message("I have no arrival date yet.")]
    step = plan_arrival(await _po(state, tools), eta)
    await apply_arrival(
        await tools.odoo(),
        step,
        note=f"Pablo (purchasing agent): expected arrival {eta}, from the forwarder's documents.",
    )
    chat.close_cards(messages, "odoo_plan")
    return [
        chat.message(
            f"{state['po']['name']} is now expected on {eta}. I'll remind you two weeks, one "
            "week and two days before, and on the day. In Odoo, you: nothing until it "
            "arrives; then count the goods and validate the receipt."
        )
    ]


# Entry points ------------------------------------------------------------------------------


async def on_files(
    state: dict[str, Any], files: list[tuple[str, bytes]], tools: Tools
) -> list[dict[str, Any]]:
    docs, problems = await _read(state, files, tools)
    return await _shipment_reply(state, docs, problems, tools)


async def on_text(state: dict[str, Any], text: str, tools: Tools) -> list[dict[str, Any]]:
    chat = _chat()
    stage = state.get("stage")
    if stage == chat.Stage.PURCHASE_ORDER:
        return [chat.message("Press the button on the purchase order above when it looks right.")]
    if re.search(r"\b(arrived|it'?s here|in the warehouse)\b", text, re.IGNORECASE):
        state.setdefault("shipment", {})["arrived"] = True
        return [
            chat.message(
                "Good. In Odoo, you: count the goods against the packing list and validate "
                "the receipt. Then send me the bills for duties, customs, local transport "
                "and handling, and I'll replace the estimates with them."
            )
        ]
    if stage == chat.Stage.LANDED_ESTIMATE:
        if re.search(r"\b(skip|later|not yet|no quote)\b", text, re.IGNORECASE):
            state["stage"] = chat.Stage.SHIPMENT
            return [
                chat.message(
                    "Fine, we'll do the costs later. Send me the freight quotation or the "
                    "booking confirmation whenever you have them."
                )
            ]
        return [
            chat.message(
                "Fill in the rates on the card above and press Estimate, or attach the freight "
                'quotation. Say "skip" to do the costs later.'
            )
        ]
    return [
        chat.message(
            "Send me the shipping documents as they come: booking confirmation, bill of "
            "lading, arrival notice, and the bills for freight, duties, customs, transport "
            'and handling. Say "arrived" when the container is in the warehouse.'
        )
    ]


async def on_action(
    state: dict[str, Any], messages: list[dict[str, Any]], action: dict[str, Any], tools: Tools
) -> list[dict[str, Any]] | None:
    """The shipment's buttons; None for any other action."""
    chat = _chat()
    kind = action.get("type")
    if kind == "confirm_po" and state.get("stage") == chat.Stage.PURCHASE_ORDER:
        return await _create_po(state, messages, tools)
    if kind == "landed_estimate" and state.get("po"):
        values = {
            k: v
            for k, v in (action.get("values") or {}).items()
            if k in EstimateInputs.__dataclass_fields__
        }
        state["estimate_inputs"] = {
            k: (float(v) if v not in (None, "") else None) for k, v in values.items()
        }
        chat.close_cards(messages, "landed_inputs")
        if state.get("stage") == chat.Stage.SHIPMENT and not state.get("actual_costs"):
            state["stage"] = chat.Stage.LANDED_ESTIMATE
        return await _estimate_reply(state, tools)
    if kind == "confirm_landed" and state.get("po"):
        return await _write_landed(state, messages, tools)
    if kind == "confirm_arrival" and state.get("po"):
        return await _set_arrival(state, messages, tools)
    return None
