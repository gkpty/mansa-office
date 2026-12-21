"""Pablo's materials step: fabric and leather Mansa bought and sent to the factory.

After the products are in Odoo, Pablo asks for the factory's consumption list
and the material invoices, shipping and duties bills. Then:

1. He reads them and matches them to the order (Claude), checks every link
   and works out the cost (code), and shows the cost build-up on a card. Gabriel
   corrects him in plain words ("44036 is the yellow"); each correction goes
   into his notes and the matching is done again.
2. On "Looks right": the sheet changes (new upholstery and supplier rows, and
   each product's fabric amount, fabric cost, External fabric flag and Product
   Cost), ticked one by one.
3. Then the Odoo plan (materials_odoo.py), and on "Write to Odoo" the writes.

State lives in ``state["materials"]``: the documents as read, Gabriel's notes,
the last matching and which fabrics' leftover is charged to the products.
"""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from ..claude.materials import (
    MaterialMatching,
    match_materials,
    read_material_document,
    reply_to_gabriel,
)
from ..exchange_rates import Rate, RateError, parse_day
from .intake import file_content, file_kind
from .materials import (
    Doc,
    Material,
    MaterialsReview,
    OrderProduct,
    doc_key,
    docs_from_state,
    foreign,
    matching_context,
    materials_card,
    review_materials,
)
from .materials_odoo import apply_materials, plan_materials
from .materials_sheet import NEW_ROW, new_rows, sheet_changes, upholstery_fixes
from .odoo_upload import Status, StepKind
from .purchasing_sheet import SUPPLIERS_TAB, UPHOLSTERY_TAB, Supplier
from .sheet_check import Fix, SheetRow, _money, document_lines

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from .order_chat import Tools

NO_MATERIALS = re.compile(
    r"\b(no|none|nothing)\b.*\b(external|bought|materials?|fabrics?)\b|^\s*(no|none)\s*\.?\s*$",
    re.IGNORECASE,
)


def _chat() -> Any:
    from . import order_chat  # here, not at the top: order_chat imports this module

    return order_chat


def _store(state: dict[str, Any]) -> dict[str, Any]:
    store: dict[str, Any] = state.setdefault("materials", {"docs": [], "notes": [], "absorb": []})
    return store


# Turns -------------------------------------------------------------------------------


async def on_files(
    state: dict[str, Any],
    files: list[tuple[str, bytes]],
    tools: Tools,
    messages: list[dict[str, Any]],
    text: str = "",
) -> list[dict[str, Any]]:
    """Read the material documents, then match and cost everything read so far."""
    store = _store(state)

    async def read(name: str, data: bytes) -> dict[str, Any]:
        kind = file_kind(name)
        content = file_content(kind, data)
        document = await read_material_document(
            tools.claude, model=tools.model, kind=kind, content=content, filename=name
        )
        return {"filename": name, "document": document.model_dump(mode="json")}

    read_now = await asyncio.gather(*(read(name, data) for name, data in files))
    store["docs"].extend(read_now)
    if text.strip():
        store["notes"].append(text.strip())
    docs = docs_from_state(read_now)
    summary = [f"• {d.filename}: {_doc_label(d)}" for d in docs]
    return await review(state, tools, messages, rematch=True, intro=summary)


async def on_text(
    state: dict[str, Any], text: str, tools: Tools, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """A correction or an answer: it goes into Pablo's notes and he matches again."""
    store = _store(state)
    if not store["docs"]:
        if NO_MATERIALS.search(text):
            state["stage"] = _chat().Stage.DONE
            return [
                _chat().message(
                    "Then the products cost what the factory charges, as they are in Odoo."
                )
            ]
        return [
            _chat().message(
                "Attach the factory's consumption list and the material invoices, and the "
                "shipping and import duties bills for them if you have them."
            )
        ]
    return await understand(state, text.strip(), tools, messages)


async def on_action(
    state: dict[str, Any],
    messages: list[dict[str, Any]],
    action: dict[str, Any],
    tools: Tools,
) -> list[dict[str, Any]] | None:
    """The materials card, its sheet changes and its Odoo plan. None: not ours."""
    chat = _chat()
    kind = action.get("type")
    stage = state.get("stage")
    store = _store(state)
    if kind == "materials_answer" and stage == chat.Stage.MATERIALS_REVIEW:
        notes = answer_notes(action.get("answers", []))
        if not notes:
            return [chat.message("Answer at least one question first.")]
        store["notes"].extend(notes)
        store["absorb"] = sorted(set(action.get("accepted", store["absorb"])))
        return await review(state, tools, messages, rematch=True)
    if kind in ("materials_recost", "materials_confirm") and stage == chat.Stage.MATERIALS_REVIEW:
        store["absorb"] = sorted(set(action.get("accepted", [])))
        if kind == "materials_recost":
            return await review(state, tools, messages, rematch=False)
        chat.close_cards(messages, "materials")
        return await _sheet_changes(state, tools)
    if kind == "apply_fixes" and store.get("check_fixes"):
        return await _apply_check(state, messages, set(action.get("accepted", [])), tools)
    if kind == "apply_fixes" and stage == chat.Stage.MATERIALS_SHEET:
        return await _apply_sheet(state, messages, set(action.get("accepted", [])), tools)
    if kind == "continue" and stage == chat.Stage.MATERIALS_SHEET:
        chat.close_cards(messages, "fixes")
        store["sheet_done"] = True
        return await _plan_or_say_why(state, tools)
    if kind == "confirm_materials" and stage == chat.Stage.MATERIALS_ODOO:
        return await _write(state, messages, tools)
    return None


def answer_notes(answers: list[dict[str, Any]]) -> list[str]:
    """Each answered question as a note: "Q: ... A: Yes. comment"."""
    notes = []
    for a in answers:
        question = str(a.get("question", "")).strip()
        reply = {"yes": "Yes.", "no": "No."}.get(str(a.get("answer") or "").lower(), "")
        comment = str(a.get("comment") or "").strip()
        if question and (reply or comment):
            notes.append(f"Q: {question} A: {' '.join(p for p in (reply, comment) if p)}")
    return notes


# Review ------------------------------------------------------------------------------


def _doc_label(d: Doc) -> str:
    doc = d.document
    if doc.kind == "consumption":
        return f"consumption list, {len(doc.consumption)} rows"
    if doc.kind == "material_invoice":
        total = f", total {doc.total:,.2f} {doc.currency or ''}" if doc.total else ""
        return f"material invoice {d.key} from {doc.vendor or '?'}, {len(doc.lines)} lines{total}"
    if doc.kind in ("shipping", "duties"):
        amount = sum(c.amount for c in doc.charges)
        return (
            f"{doc.kind} bill {d.key} from {doc.vendor or '?'}, {amount:,.2f} {doc.currency or ''}"
        )
    return "not a materials document; I'll leave it out"


async def _order_products(
    state: dict[str, Any], tools: Tools
) -> tuple[list[OrderProduct], list[SheetRow]]:
    chat = _chat()
    data = await tools.sheet.load()
    rows = chat._order_rows(state, data)
    paired = document_lines(chat.primary_document(state), rows)
    products = [
        OrderProduct(
            sku=r.sku,
            name=r.get("name"),
            supplier_ref=r.get("supplier ref"),
            fabric_name=r.get("fabric name"),
            order_text=paired[r.sku].text if r.sku in paired else "",
            quantity=(paired[r.sku].quantity or 0.0) if r.sku in paired else 0.0,
            factory_cost=_money(r.get("factory cost")),
            fabric_amount=_amount(r.get("fabric amount")),
        )
        for r in rows
    ]
    return products, rows


def _amount(text: str) -> float | None:
    try:
        value = float(text.replace(",", "").strip())
    except ValueError:
        return None
    return value if value > 0 else None


async def _review(
    state: dict[str, Any], tools: Tools, *, rematch: bool
) -> tuple[MaterialsReview, list[Doc], list[SheetRow]]:
    store = _store(state)
    docs = docs_from_state(store["docs"])
    products, rows = await _order_products(state, tools)
    if rematch or not store.get("matching"):
        upholstery = await tools.sheet.load_tab(UPHOLSTERY_TAB)
        known = [
            {k: u[k] for k in ("sku", "Supplier", "name", "Supplier Ref", "type") if u.get(k)}
            for u in upholstery
            if u.get("sku")
        ]
        matching = await match_materials(
            tools.claude,
            model=tools.model,
            context=matching_context(products, docs, known, store["notes"]),
        )
        store["matching"] = matching.model_dump(mode="json")
    matching = MaterialMatching.model_validate(store["matching"])
    supplier = Supplier(**state["supplier"])
    given = {doc_key(d.document): d.date for d in matching.dates}
    rates, rate_questions = await _rates(store, docs, tools, given)
    result = review_materials(
        matching,
        docs,
        products,
        factory=supplier.id,
        absorb_leftover=store["absorb"],
        rates=rates,
    )
    result.questions.extend(rate_questions)
    return result, docs, rows


async def _rates(
    store: dict[str, Any], docs: list[Doc], tools: Tools, given: dict[str, str]
) -> tuple[dict[str, Rate], list[str]]:
    """The rate to USD on each foreign document's date, fetched once and kept.

    A rate Gabriel gives in words ("307 is at 7.10") reaches the matching as a
    note; the rate kept here is the published one for the document's date.
    """
    kept: dict[str, dict[str, Any]] = store.setdefault("rates", {})
    questions: list[str] = []
    for d in docs:
        currency = foreign(d)
        if currency is None:
            continue
        stated = d.document.date or given.get(d.key) or given.get(doc_key(d.filename))
        day = parse_day(stated)
        if day is None:
            questions.append(
                f"What is the date of {d.key} ({currency})? I couldn't read one, so I used "
                "the latest rate for now."
            )
        saved = kept.get(d.key)
        if saved and saved["currency"] == currency and saved.get("asked") == stated:
            continue
        if tools.rates is None:
            continue
        try:
            rate = await tools.rates.per_usd(currency, day)
        except RateError as error:
            questions.append(f"I couldn't get the {currency} rate for {d.key}: {error}.")
            continue
        kept[d.key] = {**asdict(rate), "asked": stated}
    rates = {key: Rate(v["currency"], v["day"], v["per_usd"]) for key, v in kept.items()}
    return rates, questions


async def review(
    state: dict[str, Any],
    tools: Tools,
    messages: list[dict[str, Any]],
    *,
    rematch: bool,
    intro: list[str] | None = None,
) -> list[dict[str, Any]]:
    chat = _chat()
    result, _, _ = await _review(state, tools, rematch=rematch)
    state["stage"] = chat.Stage.MATERIALS_REVIEW
    chat.close_cards(messages, "materials")

    costed = [m for m in result.materials if m.lines]
    text = list(intro or [])
    if result.materials:
        text.append(
            f"This order uses {len(result.materials)} material(s) you bought: "
            + ", ".join(f"{m.name} ({len(m.products)} product(s))" for m in result.materials)
            + f". I have invoices for {len(costed)} of them; the cost build-up is below."
        )
    else:
        text.append("I found no materials you supplied for this order in these documents.")
    unsure = [m for m in result.materials if not m.sure]
    if unsure:
        text.append(
            "I'm not sure about " + ", ".join(m.name for m in unsure) + "; see the questions."
        )
    if result.costing.leftover:
        text.append(
            "Some material is left over at the factory. By default each product pays only "
            "for what it uses; tick a material below to spread its leftover over its products."
        )
    text.append(
        "Answer the questions or correct me in a message, send any missing documents, and "
        "press Looks right when the costs are right."
    )
    return [chat.message("\n".join(text), card=materials_card(result, store_absorb(state)))]


def store_absorb(state: dict[str, Any]) -> list[str]:
    return list(_store(state)["absorb"])


# Sheet -------------------------------------------------------------------------------


async def _sheet_facts(
    tools: Tools,
) -> tuple[list[dict[str, str]], dict[str, Supplier], Any]:
    data = await tools.sheet.load()
    upholstery = await tools.sheet.load_tab(UPHOLSTERY_TAB)
    return upholstery, data.suppliers, data


async def _sheet_changes(state: dict[str, Any], tools: Tools) -> list[dict[str, Any]]:
    chat = _chat()
    result, _, rows = await _review(state, tools, rematch=False)
    upholstery, suppliers, _ = await _sheet_facts(tools)
    fixes, vendors = sheet_changes(result.materials, result.costing, rows, upholstery, suppliers)
    store = _store(state)
    store["fixes"] = [asdict(f) for f in fixes]
    store["sheet_done"] = False
    store["new_row_vendors"] = vendors
    state["stage"] = chat.Stage.MATERIALS_SHEET
    if not fixes:
        _store(state)["sheet_done"] = True
        return [chat.message("The sheet already has all of this.")] + await _plan_or_say_why(
            state, tools
        )
    return [
        chat.message(
            f"First the purchasing sheet: {len(fixes)} change(s). New rows go at the end of "
            "their tab. Tick what you want and press Apply, or Continue to leave the sheet as "
            "it is.",
            card=chat.fix_card(fixes),
        )
    ]


async def _write_fixes(
    state: dict[str, Any], key: str, accepted: set[str], tools: Tools
) -> tuple[int, int, int]:
    """Write the ticked fixes kept under ``key``: cells on any tab, then new rows.
    Returns cells written, rows added and fixes left out."""
    chat = _chat()
    store = _store(state)
    fixes = [Fix(**f) for f in store.get(key, [])]
    chosen = [f for f in fixes if chat.fix_id(f) in accepted and f.proposed is not None]
    cells = [f for f in chosen if f.row != NEW_ROW]
    data = await tools.sheet.load()
    written = await tools.sheet.write_fixes(data.header, [f for f in cells if f.tab == "products"])
    written += await tools.sheet.write_tab_fixes([f for f in cells if f.tab != "products"])
    supplier_rows, _ = new_rows([f for f in chosen if f.row == NEW_ROW], {}, data.suppliers)
    added = await tools.sheet.append(SUPPLIERS_TAB, supplier_rows)
    after = (await tools.sheet.load()).suppliers if supplier_rows else data.suppliers
    _, upholstery_rows = new_rows(
        [f for f in chosen if f.rule == "new_upholstery_row"],
        store.get("new_row_vendors", {}),
        after,
    )
    added += await tools.sheet.append(UPHOLSTERY_TAB, upholstery_rows)
    return written, added, len(fixes) - len(chosen)


async def _apply_sheet(
    state: dict[str, Any], messages: list[dict[str, Any]], accepted: set[str], tools: Tools
) -> list[dict[str, Any]]:
    chat = _chat()
    written, added, left = await _write_fixes(state, "fixes", accepted, tools)
    chat.close_cards(messages, "fixes", accepted=sorted(accepted))
    _store(state)["sheet_done"] = True
    reply = [
        chat.message(
            f"Wrote {written} cell(s) and added {added} row(s) to the sheet; left "
            f"{left} change(s) out."
        )
    ]
    return reply + await _plan_or_say_why(state, tools)


async def _plan_or_say_why(state: dict[str, Any], tools: Tools) -> list[dict[str, Any]]:
    """The Odoo plan; if Odoo can't be reached, say so without losing what was done."""
    chat = _chat()
    try:
        return await _plan(state, tools)
    except Exception as error:  # noqa: BLE001 - reported to Gabriel, then he can retry
        logger.warning("materials plan failed: %s", error)
        return [
            chat.message(
                f"The sheet is done, but I couldn't read Odoo to plan its part ({error}). "
                'Nothing was written to Odoo. Say "try again" once it\'s sorted.'
            )
        ]


async def check_sheet(
    state: dict[str, Any], tools: Tools, *, intro: str = ""
) -> list[dict[str, Any]]:
    """Asked for in words: the upholstery and suppliers tabs against the invoices."""
    chat = _chat()
    result, _, _ = await _review(state, tools, rematch=False)
    upholstery, suppliers, _ = await _sheet_facts(tools)
    fixes = upholstery_fixes(result.materials, upholstery, suppliers)
    _store(state)["check_fixes"] = [asdict(f) for f in fixes]
    if not fixes:
        return [
            chat.message(
                (intro + " " if intro else "")
                + "The upholstery rows of this order's materials agree with their invoices "
                "and the suppliers tab."
            )
        ]
    return [
        chat.message(
            (intro + "\n" if intro else "")
            + f"{len(fixes)} change(s) to the upholstery tab, from the invoices and the "
            "suppliers tab. Tick what's right and press Apply; then I'll match again with "
            "the corrected sheet.",
            card=chat.fix_card(fixes),
        )
    ]


async def _apply_check(
    state: dict[str, Any], messages: list[dict[str, Any]], accepted: set[str], tools: Tools
) -> list[dict[str, Any]]:
    chat = _chat()
    written, _, left = await _write_fixes(state, "check_fixes", accepted, tools)
    chat.close_cards(messages, "fixes", accepted=sorted(accepted))
    _store(state)["check_fixes"] = []
    intro = [f"Wrote {written} cell(s) in the upholstery tab; left {left} out."]
    return await review(state, tools, messages, rematch=True, intro=intro)


def _open_card(messages: list[dict[str, Any]], kind: str) -> bool:
    return any(
        (m.get("card") or {}).get("type") == kind and m["card"].get("open") for m in messages
    )


async def retry(
    state: dict[str, Any], tools: Tools, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Do the step the conversation is at again (after an error, or when asked)."""
    chat = _chat()
    stage = state.get("stage")
    if stage == chat.Stage.MATERIALS_SHEET and not _store(state).get("sheet_done"):
        if _open_card(messages, "fixes"):
            # The list is on screen: its buttons say what "go on" means.
            return [
                chat.message(
                    "The sheet changes are on the list above: press Apply to write the "
                    "ticked ones, or Continue to leave the sheet as it is. Then I plan Odoo."
                )
            ]
        return await _sheet_changes(state, tools)
    if stage in (chat.Stage.MATERIALS_SHEET, chat.Stage.MATERIALS_ODOO):
        chat.close_cards(messages, "odoo_plan")
        return await _plan(state, tools)
    return await review(state, tools, messages, rematch=False)


# Gabriel's words ---------------------------------------------------------------------


def _recent(messages: list[dict[str, Any]], limit: int = 10) -> list[dict[str, str]]:
    return [
        {"from": m.get("from", ""), "text": (m.get("text") or "")[:1500]}
        for m in messages[-limit:]
        if m.get("text")
    ]


async def understand(
    state: dict[str, Any], text: str, tools: Tools, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Work out what the message asks for, answer it, and act: a correction is
    matched again, a sheet check gets its list of changes, a question an answer."""
    chat = _chat()
    store = _store(state)
    result, _, _ = await _review(state, tools, rematch=False)
    upholstery, suppliers, _ = await _sheet_facts(tools)
    skus = {m.sku for m in result.materials}
    mentioned = {u.get("sku", "") for u in upholstery if u.get("sku") and u["sku"] in text}
    context = {
        "conversation": _recent(messages),
        "current": {
            "materials": [
                {
                    "sku": m.sku,
                    "name": m.name,
                    "kind": m.kind,
                    "vendor": m.vendor,
                    "vendor_code": m.vendor_code,
                    "invoices": sorted({ln.doc for ln in m.lines}),
                    "products": m.products,
                    "consumption_per_piece": m.consumption_text,
                    "width_m": m.width_m if m.kind == "fabric" else None,
                    "sure": m.sure,
                    "why": m.reason,
                }
                for m in result.materials
            ],
            "questions": result.questions,
            "problems": result.problems,
        },
        "upholstery_rows": [
            {k: v for k, v in u.items() if v and k in UPHOLSTERY_FACTS}
            for u in upholstery
            if u.get("sku") in skus | mentioned
        ],
        "suppliers_tab": [
            {"id": s.id, "name": s.name, "company": s.company} for s in suppliers.values()
        ],
        "gabriels_notes": store["notes"],
        "message": text,
    }
    answer = await reply_to_gabriel(tools.claude, model=tools.model, context=context)
    if answer.note:
        store["notes"].append(answer.note)
    if answer.intent == "check_sheet":
        return await check_sheet(state, tools, intro=answer.reply)
    if answer.intent == "retry":
        return [chat.message(answer.reply)] + await retry(state, tools, messages)
    if answer.intent == "correction" and state.get("stage") == chat.Stage.MATERIALS_REVIEW:
        return await review(state, tools, messages, rematch=True, intro=[answer.reply])
    return [chat.message(answer.reply)]


UPHOLSTERY_FACTS = ("_row", "sku", "Supplier", "name", "Supplier Ref", "Brand", "type")


# Odoo --------------------------------------------------------------------------------


async def _plan(state: dict[str, Any], tools: Tools) -> list[dict[str, Any]]:
    chat = _chat()
    result, _, _ = await _review(state, tools, rematch=False)
    supplier = Supplier(**state["supplier"])
    plan = await plan_materials(
        await tools.odoo(),
        result,
        factory_vendor=supplier.company or supplier.name,
        parts=(await tools.sheet.load()).parts,
    )
    state["stage"] = chat.Stage.MATERIALS_ODOO
    counts = {s: len(plan.by_status(s)) for s in Status}
    text = (
        f"In Odoo I'll create {counts[Status.CREATE]} record(s) and update "
        f"{counts[Status.UPDATE]}: the units, material vendors, a product per material at "
        "its landed cost with the vendor's price, a draft purchase order per material "
        "invoice delivered to the factory, a subcontracting BoM per product, and each "
        "product's cost. Kits are bought from the factory as their parts, so the parts "
        "carry the subcontracting and the material."
    )
    if counts[Status.QUESTION]:
        text += f" {counts[Status.QUESTION]} are held back; the reason is on each."
    return [chat.message(text, card=chat.plan_card(plan, action="confirm_materials"))]


async def _write(
    state: dict[str, Any], messages: list[dict[str, Any]], tools: Tools
) -> list[dict[str, Any]]:
    chat = _chat()
    result, _, _ = await _review(state, tools, rematch=False)
    supplier = Supplier(**state["supplier"])
    odoo = await tools.odoo()
    plan = await plan_materials(
        odoo,
        result,
        factory_vendor=supplier.company or supplier.name,
        parts=(await tools.sheet.load()).parts,
    )
    run_id = f"pablo-{uuid.uuid4().hex[:8]}"
    done = await apply_materials(odoo, plan, run_id=run_id)
    chat.close_cards(messages, "odoo_plan", run=run_id)
    state["stage"] = chat.Stage.DONE
    made = [s for s in done if s.status == Status.CREATE]
    changed = [s for s in done if s.status == Status.UPDATE]
    held = plan.by_status(Status.QUESTION) + [s for s in done if s.status == Status.QUESTION]
    lines = [f"Done (run {run_id}): created {len(made)} record(s) and updated {len(changed)}."]
    for s in done:
        if s.kind in (StepKind.MATERIAL_PO, StepKind.PRODUCT_COST) and s.odoo_id:
            model = "purchase.order" if s.kind == StepKind.MATERIAL_PO else "product.template"
            lines.append(
                f"• {s.summary}: {tools.odoo_url}/web#id={s.odoo_id}&model={model}&view_type=form"
            )
    if held:
        lines.append("Held back: " + "; ".join(f"{s.kind} {s.sku} ({s.note})" for s in held))
    lines.append(
        "In Odoo, you: the fabric purchase orders are drafts; check each against its "
        "invoice and press Confirm Order."
    )
    return [chat.message("\n".join(lines))]


__all__ = ["Material", "on_action", "on_files", "on_text", "review", "sheet_changes"]
