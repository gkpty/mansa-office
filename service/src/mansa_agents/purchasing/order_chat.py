"""Pablo's conversation for uploading a supplier order into Odoo.

Gabriel says which supplier; Pablo asks for the proforma invoice and any
reference files, reads them, lines them up with the purchasing sheet, lists
what is wrong in the sheet with a fix for each, writes the fixes Gabriel
accepts, shows what will be created in Odoo and creates it once Gabriel
confirms. Then he asks about materials bought from other vendors.

The conversation is a small state machine. Claude reads documents and wording;
code decides each step; Gabriel answers with the buttons on Pablo's cards
(``apply_fixes``, ``continue``, ``confirm_odoo``) or with a message.

State and messages are plain JSON so the service can keep them in its database.
"""

from __future__ import annotations

import asyncio
import re
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

import anthropic

from ..claude.reader import read_purchase_order
from ..claude.schemas import PurchaseOrderExtraction
from ..claude.typos import find_typos
from ..files.excel import workbook_to_text
from .intake import file_kind
from .odoo_upload import Odoo, Status, Step, StepKind, UploadPlan, apply_plan, plan_upload
from .plan import arithmetic_questions, check_arithmetic
from .purchasing_sheet import PurchasingSheet, SheetData, Supplier
from .sheet_check import (
    Fix,
    SheetRow,
    Vocabulary,
    check_rows,
    document_lines,
    merge_fixes,
)

KIND_LABEL = {
    "proforma_invoice": "proforma invoice",
    "order_sheet": "order sheet",
    "container_loading": "container loading list",
    "purchase_order": "purchase order",
    "other": "document",
}
PRIMARY_ORDER = ["proforma_invoice", "order_sheet", "container_loading", "purchase_order", "other"]


class Stage(StrEnum):
    START = "start"
    AWAITING_FILES = "awaiting_files"
    SHEET_REVIEW = "sheet_review"
    ODOO_REVIEW = "odoo_review"
    EXTERNAL_MATERIALS = "external_materials"


def now() -> str:
    return datetime.now(UTC).isoformat()


def message(
    text: str,
    *,
    sender: str = "agent",
    card: dict[str, Any] | None = None,
    files: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": uuid.uuid4().hex,
        "from": sender,
        "text": text,
        "sentAt": now(),
        "card": card,
        "files": files or [],
    }


GREETING = (
    "Hi, I'm Pablo. I can upload a supplier's order into Odoo: tell me which supplier "
    "(for example S4), and I'll ask for the proforma invoice."
)


@dataclass
class Tools:
    """What Pablo works with. Built per request so credentials are read when needed."""

    claude: anthropic.AsyncAnthropic
    model: str
    sheet: PurchasingSheet
    odoo: Callable[[], Awaitable[Odoo]]  # opens a connection; the caller closes nothing
    odoo_url: str


# Fixes -------------------------------------------------------------------------------


def fix_id(fix: Fix) -> str:
    return f"{fix.row}:{fix.column}:{fix.rule}"


def fix_key(fix: Fix) -> str:
    """Same problem, same proposal: a rejected fix is not asked again."""
    return f"{fix.row}:{fix.column}:{fix.proposed}"


def fix_card(fixes: list[Fix]) -> dict[str, Any]:
    return {
        "type": "fixes",
        "open": True,
        "items": [{"id": fix_id(f), **asdict(f), "question": f.is_question} for f in fixes],
    }


def plan_card(plan: UploadPlan) -> dict[str, Any]:
    return {
        "type": "odoo_plan",
        "open": True,
        "counts": {s.value: len(plan.by_status(s)) for s in Status},
        "questions": plan.questions,
        "steps": [
            {
                "kind": s.kind.value,
                "sku": s.sku,
                "status": s.status.value,
                "summary": s.summary,
                "note": s.note,
            }
            for s in plan.steps
        ],
    }


def close_cards(messages: list[dict[str, Any]], card_type: str, **extra: Any) -> None:
    for m in messages:
        card = m.get("card")
        if card and card.get("type") == card_type and card.get("open"):
            card["open"] = False
            card.update(extra)


# Steps -------------------------------------------------------------------------------


def find_supplier(text: str, suppliers: dict[str, Supplier]) -> Supplier | None:
    code = re.search(r"\bS\s?(\d{1,3})\b", text, re.IGNORECASE)
    if code and f"S{code.group(1)}" in suppliers:
        return suppliers[f"S{code.group(1)}"]
    lowered = text.lower()
    named = [
        s
        for s in suppliers.values()
        if (s.name and re.search(rf"\b{re.escape(s.name.lower())}\b", lowered))
        or (s.company and s.company.lower() in lowered)
    ]
    return named[0] if len(named) == 1 else None


async def on_text(state: dict[str, Any], text: str, tools: Tools) -> list[dict[str, Any]]:
    """A typed message. Files come through ``on_files``; card buttons through ``on_action``."""
    stage = state.get("stage", Stage.START)
    if stage != Stage.START and re.search(
        r"\b(start over|restart|cancel|new order)\b", text, re.IGNORECASE
    ):
        state.clear()
        state["stage"] = stage = Stage.START

    if stage == Stage.START:
        data = await tools.sheet.load()
        supplier = find_supplier(text, data.suppliers)
        if supplier is None:
            names = ", ".join(f"{s.id} {s.name}" for s in list(data.suppliers.values())[:12])
            return [message(f"Which supplier is it for? The sheet has {names}…")]
        state.update(stage=Stage.AWAITING_FILES, supplier=asdict(supplier))
        return [
            message(
                f"Great, an order from {supplier.name} ({supplier.id}, {supplier.company}). "
                "Please hand me the proforma invoice and any reference files you have, such "
                "as the container loading list or the order sheet. PDF or Excel."
            )
        ]
    if stage == Stage.AWAITING_FILES:
        return [message("Attach the proforma invoice and any reference files with the paperclip.")]
    if stage == Stage.SHEET_REVIEW:
        return [
            message(
                "Tick the fixes you want on the list above and press Apply. Press Continue "
                "when the sheet looks right."
            )
        ]
    if stage == Stage.ODOO_REVIEW:
        return [message("Press Create in Odoo on the list above when it looks right.")]
    return [message('Noted. Say "new order" to upload another order.')]


async def on_files(
    state: dict[str, Any], files: list[tuple[str, bytes]], tools: Tools
) -> list[dict[str, Any]]:
    """Read the documents, line them up with the sheet and list what needs fixing."""
    if state.get("stage") not in (Stage.AWAITING_FILES, Stage.SHEET_REVIEW):
        return [message("Tell me first which supplier the order is for.")]

    async def read(filename: str, data: bytes) -> PurchaseOrderExtraction:
        kind = file_kind(filename)
        content: bytes | str = data if kind == "pdf" else workbook_to_text(data)
        result = await read_purchase_order(
            tools.claude, model=tools.model, kind=kind, content=content, filename=filename
        )
        return result.extraction

    extractions = await asyncio.gather(*(read(name, data) for name, data in files))
    documents = state.setdefault("documents", [])
    for (name, _), extraction in zip(files, extractions, strict=True):
        documents.append({"filename": name, "extraction": extraction.model_dump(mode="json")})
    return await check_order(state, tools, intro=_read_summary(files, extractions))


def _read_summary(
    files: list[tuple[str, bytes]], extractions: list[PurchaseOrderExtraction]
) -> list[str]:
    lines = []
    for (name, _), ex in zip(files, extractions, strict=True):
        h = ex.header
        bits = [f"{len(ex.lines)} lines"]
        if h.total is not None:
            bits.append(f"total {h.total:,.2f} {h.currency or ''}".strip())
        lines.append(f"• {name}: {KIND_LABEL[h.document_kind]}, " + ", ".join(bits))
        for q in arithmetic_questions(check_arithmetic(ex)):
            lines.append(f"  ⚠ {q.text}")
    return lines


def primary_document(state: dict[str, Any]) -> PurchaseOrderExtraction:
    docs = [PurchaseOrderExtraction.model_validate(d["extraction"]) for d in state["documents"]]
    return min(docs, key=lambda d: PRIMARY_ORDER.index(d.header.document_kind))


async def check_order(
    state: dict[str, Any], tools: Tools, *, intro: list[str] | None = None
) -> list[dict[str, Any]]:
    """Line the order up with the sheet, check its rows, and present the fixes."""
    supplier = Supplier(**state["supplier"])
    document = primary_document(state)
    data = await tools.sheet.load()
    candidates = data.supplier_rows(supplier.id)
    paired = document_lines(document, candidates)
    order_rows = [r for r in candidates if r.sku in paired]
    state["order_skus"] = [r.sku for r in order_rows]
    state["stage"] = Stage.SHEET_REVIEW

    used = {p.code for p in paired.values()}
    missing = [ln for ln in document.lines if ln.vendor_code is None or ln.vendor_code not in used]
    rule_fixes = check_rows(
        order_rows,
        vocabulary=Vocabulary.from_rows(data.rows),
        parts=data.parts,
        document=paired,
    )
    typo_fixes = (
        await find_typos(tools.claude, model=tools.model, rows=order_rows) if order_rows else []
    )
    rejected = set(state.get("rejected", []))
    fixes = [f for f in merge_fixes(rule_fixes, typo_fixes) if fix_key(f) not in rejected]
    state["fixes"] = [asdict(f) for f in fixes]

    text = list(intro or [])
    text.append(
        f"{len(order_rows)} of {len(document.lines)} lines are in the purchasing sheet "
        f"(rows {', '.join(str(r.number) for r in order_rows[:3])}{'…' if len(order_rows) > 3 else ''})."
    )
    if missing:
        text.append(
            "Not in the sheet yet: "
            + "; ".join(f"{ln.vendor_code or 'no code'} {ln.name}" for ln in missing)
            + ". Add them at the end of the sheet and send me the files again; drafting "
            "those rows myself is next on my list."
        )
    out = [message("\n".join(text))]
    out.append(_fixes_message(fixes))
    return out


def _fixes_message(fixes: list[Fix]) -> dict[str, Any]:
    if not fixes:
        return message(
            "The sheet's rows for this order look right.",
            card={"type": "fixes", "open": True, "items": []},
        )
    questions = sum(f.is_question for f in fixes)
    return message(
        f"I found {len(fixes)} thing(s) to check in the sheet"
        + (f", {questions} of them questions I can't answer myself" if questions else "")
        + ". Tick the fixes you want and press Apply; anything you leave unticked stays as it is.",
        card=fix_card(fixes),
    )


async def on_action(
    state: dict[str, Any], messages: list[dict[str, Any]], action: dict[str, Any], tools: Tools
) -> list[dict[str, Any]]:
    kind = action.get("type")
    stage = state.get("stage")
    if kind == "apply_fixes" and stage == Stage.SHEET_REVIEW:
        return await _apply_fixes(state, messages, set(action.get("accepted", [])), tools)
    if kind == "continue" and stage == Stage.SHEET_REVIEW:
        close_cards(messages, "fixes")
        return await _plan_odoo(state, tools)
    if kind == "confirm_odoo" and stage == Stage.ODOO_REVIEW:
        return await _create_in_odoo(state, messages, tools)
    return [message("That button belongs to an earlier step; we're past it now.")]


async def _apply_fixes(
    state: dict[str, Any], messages: list[dict[str, Any]], accepted: set[str], tools: Tools
) -> list[dict[str, Any]]:
    fixes = [Fix(**f) for f in state.get("fixes", [])]
    chosen = [f for f in fixes if fix_id(f) in accepted and f.proposed is not None]
    rejected = [f for f in fixes if fix_id(f) not in accepted and f.proposed is not None]
    state["rejected"] = sorted(set(state.get("rejected", [])) | {fix_key(f) for f in rejected})
    data = await tools.sheet.load()
    written = await tools.sheet.write_fixes(data.header, chosen)
    close_cards(messages, "fixes", accepted=sorted(accepted))
    reply = [
        message(
            f"Wrote {len(chosen)} fix(es) to the sheet ({written} cell(s)); left "
            f"{len(rejected)} as they were. Checking the rows again…"
        )
    ]
    again = await check_order(state, tools)
    if not state["fixes"]:
        close_cards(messages, "fixes")
        return reply + await _plan_odoo(state, tools)
    return reply + again[-1:]


def _order_rows(state: dict[str, Any], data: SheetData) -> list[SheetRow]:
    wanted = set(state.get("order_skus", []))
    return [r for r in data.rows if r.sku in wanted]


async def _plan_odoo(state: dict[str, Any], tools: Tools) -> list[dict[str, Any]]:
    data = await tools.sheet.load()
    rows = _order_rows(state, data)
    supplier = Supplier(**state["supplier"])
    odoo = await tools.odoo()
    plan = await plan_upload(
        odoo,
        data.catalog(rows),
        data.parts,
        vendor_name=supplier.company or supplier.name,
        hold=state.get("hold", {}),
    )
    state["stage"] = Stage.ODOO_REVIEW
    counts = {s: len(plan.by_status(s)) for s in Status}
    text = (
        f"The sheet is ready. In Odoo I'll create {counts[Status.CREATE]} record(s): products, "
        "vendor prices with the supplier's codes, kit parts and BoMs for multibox products, and "
        "packagings for cartons that hold several pieces."
    )
    if counts[Status.EXISTS]:
        text += f" {counts[Status.EXISTS]} already exist and stay as they are."
    if counts[Status.QUESTION]:
        text += f" {counts[Status.QUESTION]} are held back; the reason is on each."
    return [message(text + " Check the list and press Create in Odoo.", card=plan_card(plan))]


async def _create_in_odoo(
    state: dict[str, Any], messages: list[dict[str, Any]], tools: Tools
) -> list[dict[str, Any]]:
    data = await tools.sheet.load()
    rows = _order_rows(state, data)
    supplier = Supplier(**state["supplier"])
    odoo = await tools.odoo()
    plan = await plan_upload(
        odoo,
        data.catalog(rows),
        data.parts,
        vendor_name=supplier.company or supplier.name,
        hold=state.get("hold", {}),
    )
    run_id = f"pablo-{uuid.uuid4().hex[:8]}"
    done = await apply_plan(odoo, plan, run_id=run_id)
    close_cards(messages, "odoo_plan", run=run_id)
    created = [s for s in done if s.status == Status.CREATE and s.odoo_id]
    products = [s for s in created if s.kind in (StepKind.PRODUCT, StepKind.PART)]
    held = plan.by_status(Status.QUESTION) + [s for s in done if s.status == Status.QUESTION]
    state["stage"] = Stage.EXTERNAL_MATERIALS
    state["created"] = [{"sku": s.sku, "kind": s.kind.value, "id": s.odoo_id} for s in created]

    lines = [
        f"Done (run {run_id}): created {len(created)} record(s) in Odoo, "
        f"{len(products)} of them products."
    ]
    for s in products[:30]:
        lines.append(
            f"• {s.sku}: {tools.odoo_url}/web#id={s.odoo_id}&model=product.template&view_type=form"
        )
    if held:
        lines.append("Held back: " + "; ".join(f"{s.kind} {s.sku} ({s.note})" for s in held))
    return [message("\n".join(lines)), _external_materials_question(rows)]


def _external_materials_question(rows: list[SheetRow]) -> dict[str, Any]:
    marked = [r.sku for r in rows if r.get("External fabric").upper() == "TRUE"]
    unknown = [
        r.sku
        for r in rows
        if r.get("External fabric") == "" and (r.get("fabric name") or r.get("upholstery"))
    ]
    text = [
        "Were any materials for these products bought from other vendors, such as fabric "
        "sent to the factory?"
    ]
    if marked:
        text.append("The sheet says yes for: " + ", ".join(marked) + ".")
    if unknown:
        text.append("It doesn't say for: " + ", ".join(unknown) + ".")
    text.append(
        "For each external fabric I'll need the factory's consumption per piece, the fabric "
        "supplier's order (amount sent and cost), the fabric's shipping and its import duties. "
        "Building those costs into Odoo, then the draft purchase order and its landed costs, "
        "are the next steps I'm being built for."
    )
    return message(" ".join(text))


def first_messages() -> list[dict[str, Any]]:
    return [message(GREETING)]


__all__ = [
    "Stage",
    "Step",
    "Tools",
    "first_messages",
    "on_action",
    "on_files",
    "on_text",
]
