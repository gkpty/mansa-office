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
from ..exchange_rates import ExchangeRates
from ..files.images import optimise_photo
from ..google_drive import DriveError, Photo, ProductPhotos, folder_id_from
from . import materials_chat, photo_sort, shipment_chat
from .intake import file_content, file_kind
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
    MATERIALS_REVIEW = "materials_review"
    MATERIALS_SHEET = "materials_sheet"
    MATERIALS_ODOO = "materials_odoo"
    DONE = "done"  # products and materials done; the purchase order comes next
    PURCHASE_ORDER = "purchase_order"
    LANDED_ESTIMATE = "landed_estimate"
    SHIPMENT = "shipment"


MATERIAL_STAGES = (
    Stage.EXTERNAL_MATERIALS,
    Stage.MATERIALS_REVIEW,
    Stage.MATERIALS_SHEET,
    Stage.MATERIALS_ODOO,
)
SHIPMENT_STAGES = (Stage.PURCHASE_ORDER, Stage.LANDED_ESTIMATE, Stage.SHIPMENT)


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
    photos: ProductPhotos | None = None  # None: Google Drive is not set up
    rates: ExchangeRates | None = None  # None: documents in another currency are held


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


def plan_card(plan: UploadPlan, *, action: str = "confirm_odoo") -> dict[str, Any]:
    return {
        "type": "odoo_plan",
        "open": True,
        "action": action,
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


async def on_text(
    state: dict[str, Any],
    text: str,
    tools: Tools,
    messages: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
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
                "as the container loading list or the order sheet. PDF, Excel, CSV, JPEG or PNG."
            )
        ]
    if (folder := folder_id_from(text)) and state.get("order_skus"):
        return await _propose_photos(state, folder, tools)
    if (
        stage in (Stage.ODOO_REVIEW, Stage.EXTERNAL_MATERIALS, Stage.DONE)
        and state.get("created") is not None
        and re.search(r"\b(photos?|pictures?|images?)\b", text, re.IGNORECASE)
    ):
        # Check Odoo again: what is missing, photos included, goes on a new list.
        return await _plan_odoo(state, tools)
    if stage in MATERIAL_STAGES:
        return await _then_order(
            state, tools, await materials_chat.on_text(state, text, tools, messages or [])
        )
    if stage in SHIPMENT_STAGES:
        return await shipment_chat.on_text(state, text, tools)
    if stage == Stage.DONE:
        return await shipment_chat.start(state, tools)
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
        return [message("Press the button on the list above when it looks right.")]
    return [message('Noted. Say "new order" to upload another order.')]


async def on_files(
    state: dict[str, Any],
    files: list[tuple[str, bytes]],
    tools: Tools,
    messages: list[dict[str, Any]] | None = None,
    text: str = "",
) -> list[dict[str, Any]]:
    """Read the documents, line them up with the sheet and list what needs fixing."""
    if state.get("stage") in MATERIAL_STAGES:
        return await _then_order(
            state, tools, await materials_chat.on_files(state, files, tools, messages or [], text)
        )
    if state.get("stage") in (*SHIPMENT_STAGES, Stage.DONE):
        if state.get("stage") == Stage.DONE:
            return await shipment_chat.start(state, tools)
        return await shipment_chat.on_files(state, files, tools)
    if state.get("stage") not in (Stage.AWAITING_FILES, Stage.SHEET_REVIEW):
        return [message("Tell me first which supplier the order is for.")]

    async def read(filename: str, data: bytes) -> PurchaseOrderExtraction:
        kind = file_kind(filename)
        content = file_content(kind, data)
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
    if action.get("type") == "confirm_photos" and state.get("photo_sort"):
        return await _file_photos(state, messages, set(action.get("accepted", [])), tools)
    handled = await materials_chat.on_action(state, messages, action, tools)
    if handled is not None:
        return await _then_order(state, tools, handled)
    handled = await shipment_chat.on_action(state, messages, action, tools)
    if handled is not None:
        return handled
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


async def _then_order(
    state: dict[str, Any], tools: Tools, replies: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Once the materials step is done, go straight on to the purchase order."""
    if state.get("stage") == Stage.DONE and not state.get("po"):
        return replies + await shipment_chat.start(state, tools)
    return replies


def _order_rows(state: dict[str, Any], data: SheetData) -> list[SheetRow]:
    wanted = set(state.get("order_skus", []))
    return [r for r in data.rows if r.sku in wanted]


async def _make_plan(state: dict[str, Any], tools: Tools) -> tuple[UploadPlan, list[SheetRow]]:
    """The Odoo plan for the order's rows, photos from Drive included."""
    data = await tools.sheet.load()
    rows = _order_rows(state, data)
    supplier = Supplier(**state["supplier"])
    photos: dict[str, Photo | str] | None = None
    drive_problem = ""
    if tools.photos is None:
        drive_problem = "Google Drive is not set up (PRODUCTS_DRIVE_FOLDER_ID)"
    else:
        try:
            photos = await tools.photos.first_photos(supplier.id, [r.sku for r in rows])
        except DriveError as e:
            drive_problem = f"Google Drive: {e}"
    plan = await plan_upload(
        await tools.odoo(),
        data.catalog(rows),
        data.parts,
        vendor_name=supplier.company or supplier.name,
        hold=state.get("hold", {}),
        photos=photos,
        photos_unavailable=drive_problem,
    )
    return plan, rows


def _drive_problem(plan: UploadPlan) -> str:
    """The reason photo steps are held when Drive itself failed, said once."""
    notes = {s.note for s in plan.by_status(Status.QUESTION) if s.kind == StepKind.PHOTO}
    return next((n for n in notes if n.startswith("Google Drive")), "")


async def _plan_odoo(state: dict[str, Any], tools: Tools) -> list[dict[str, Any]]:
    plan, _ = await _make_plan(state, tools)
    state["stage"] = Stage.ODOO_REVIEW
    counts = {s: len(plan.by_status(s)) for s in Status}
    first_time = not state.get("created")
    if first_time:
        text = (
            f"The sheet is ready. In Odoo I'll create {counts[Status.CREATE]} record(s): "
            "products, their photos from Drive, vendor prices with the supplier's codes, kit "
            "parts and BoMs for multibox products, and packagings for cartons that hold "
            "several pieces."
        )
    else:
        new_photos = sum(1 for s in plan.by_status(Status.CREATE) if s.kind == StepKind.PHOTO)
        others = counts[Status.CREATE] - new_photos
        bits = []
        if new_photos:
            bits.append(f"add {new_photos} photo(s)")
        if others:
            bits.append(f"create {others} record(s)")
        if counts[Status.UPDATE]:
            bits.append(f"update {counts[Status.UPDATE]} record(s) I made, to match the sheet")
        text = (
            "I checked Odoo against the sheet again. I'll " + ", ".join(bits) + "."
            if bits
            else "I checked Odoo against the sheet again: nothing to add or change."
        )
    if counts[Status.UPDATE] and first_time:
        text += f" {counts[Status.UPDATE]} record(s) I made earlier differ and will be updated."
    if counts[Status.EXISTS]:
        text += f" {counts[Status.EXISTS]} already match and stay as they are."
    if problem := _drive_problem(plan):
        text += (
            f" I can't add photos yet. {problem.removeprefix('Google Drive: ')} "
            'Tell me "add the photos" once that is done.'
        )
    elif counts[Status.QUESTION]:
        text += f" {counts[Status.QUESTION]} are held back; the reason is on each."
    if counts[Status.CREATE] or counts[Status.UPDATE]:
        text += " Check the list and press the button to write it to Odoo."
    return [message(text, card=plan_card(plan))]


async def _create_in_odoo(
    state: dict[str, Any], messages: list[dict[str, Any]], tools: Tools
) -> list[dict[str, Any]]:
    plan, rows = await _make_plan(state, tools)
    run_id = f"pablo-{uuid.uuid4().hex[:8]}"
    done = await apply_plan(
        await tools.odoo(),
        plan,
        run_id=run_id,
        photo_bytes=_optimised(tools.photos) if tools.photos else None,
    )
    close_cards(messages, "odoo_plan", run=run_id)
    created = [s for s in done if s.status == Status.CREATE and s.odoo_id]
    updated = [s for s in done if s.status == Status.UPDATE]
    products = [s for s in created if s.kind in (StepKind.PRODUCT, StepKind.PART)]
    photos = [s for s in created if s.kind == StepKind.PHOTO]
    held = plan.by_status(Status.QUESTION) + [s for s in done if s.status == Status.QUESTION]
    first_time = not state.get("created")
    state["stage"] = state.pop("return_stage", Stage.EXTERNAL_MATERIALS)
    state.setdefault("created", []).extend(
        {"sku": s.sku, "kind": s.kind.value, "id": s.odoo_id}
        for s in created
        if s.kind != StepKind.PHOTO
    )

    others = len(created) - len(photos)
    bits = []
    if others:
        bits.append(f"created {others} record(s), {len(products)} of them products")
    if photos:
        bits.append(f"added {len(photos)} photo(s)")
    if updated:
        bits.append(f"updated {len(updated)} record(s)")
    lines = [f"Done (run {run_id}): " + (", ".join(bits) if bits else "nothing to write") + "."]
    for s in updated:
        lines.append(f"• {s.kind} {s.sku}: {s.note}")
    link_ids = {s.sku: s.odoo_id for s in products}
    link_ids.update({s.sku: s.odoo_id for s in photos if s.sku not in link_ids})
    for sku, odoo_id in list(link_ids.items())[:30]:
        lines.append(
            f"• {sku}: {tools.odoo_url}/web#id={odoo_id}&model=product.template&view_type=form"
        )
    drive = _drive_problem(plan)
    if drive:
        lines.append(f"No photos added: {drive}")
    no_folder = [
        s.sku
        for s in held
        if s.kind == StepKind.PHOTO and s.note.startswith(("no folder", "no photos", "no image"))
    ]
    if no_folder and not drive:
        lines.append(
            f"{len(no_folder)} product(s) have no photos in Drive yet. If you have them, "
            "put them in one Drive folder, mixed is fine, share it with me as Editor and "
            "paste its link here: I'll sort them into each SKU's folder, optimise them and "
            "add them to the products."
        )
    held = [s for s in held if not (drive and s.kind == StepKind.PHOTO and s.note == drive)]
    if held:
        lines.append("Held back: " + "; ".join(f"{s.kind} {s.sku} ({s.note})" for s in held))
    reply = [message("\n".join(lines))]
    if first_time:
        reply.append(_external_materials_question(rows))
    return reply


def _optimised(photos: ProductPhotos) -> Callable[[Photo], Awaitable[bytes]]:
    """Photos go to Odoo optimised, whether or not Drive has a finished copy."""

    async def download(photo: Photo) -> bytes:
        data = await photos.download(photo)
        try:
            return await asyncio.to_thread(optimise_photo, data)
        except ValueError:
            return data

    return download


async def _propose_photos(state: dict[str, Any], folder: str, tools: Tools) -> list[dict[str, Any]]:
    if tools.photos is None:
        return [message("Google Drive is not set up for me (PRODUCTS_DRIVE_FOLDER_ID).")]
    data = await tools.sheet.load()
    products = [photo_sort.Product.from_row(r) for r in _order_rows(state, data)]
    try:
        items = await photo_sort.propose(
            tools.photos.drive, tools.claude, tools.model, folder, products
        )
    except DriveError as e:
        return [
            message(
                f"I can't open that folder ({e}). Share it with {tools.photos.drive.account} "
                "as Editor and send the link again."
            )
        ]
    if not items:
        return [message("That folder has no JPEG or PNG photos.")]
    state["photo_sort"] = {"folder": folder, "items": [asdict(i) for i in items]}
    known = [i for i in items if i.sku]
    skus = {i.sku for i in known}
    missing = [p.sku for p in products if p.sku not in skus]
    text = (
        f"I found {len(items)} photo(s): {len(known)} for {len(skus)} product(s)"
        + (f", and {len(items) - len(known)} I can't place" if len(known) < len(items) else "")
        + ". Untick any that are wrong and press File photos: each goes to its SKU folder "
        "(the original in og-photos, an optimised copy in photos)."
    )
    if missing:
        text += f" No photo for: {', '.join(missing[:12])}{'…' if len(missing) > 12 else ''}."
    return [message(text, card=photo_sort.sort_card(items))]


async def _file_photos(
    state: dict[str, Any], messages: list[dict[str, Any]], accepted: set[str], tools: Tools
) -> list[dict[str, Any]]:
    assert tools.photos is not None
    supplier = Supplier(**state["supplier"])
    folder = await tools.photos.supplier_folder(supplier.id)
    if folder is None:
        return [message(f"There is no {supplier.id} folder in products; make it and try again.")]
    items = [
        photo_sort.SortItem(**i)
        for i in state.pop("photo_sort")["items"]
        if i["file_id"] in accepted and i["sku"]
    ]
    filed = await photo_sort.file_photos(tools.photos.drive, folder, items)
    close_cards(messages, "photo_sort", accepted=sorted(accepted))
    tools.photos = ProductPhotos(tools.photos.drive, tools.photos.root)  # read the folders again
    lines = [
        f"Filed {sum(filed.skus.values())} photo(s) for {len(filed.skus)} product(s) in "
        f"products/{supplier.id}, {filed.optimised} optimised copies made."
    ]
    lines += [f"• {p}" for p in filed.problems[:8]]
    reply = [message("\n".join(lines))]
    if state.get("created") is not None:
        if state.get("stage") != Stage.ODOO_REVIEW:
            state["return_stage"] = state.get("stage")
        reply += await _plan_odoo(state, tools)
    else:
        reply.append(message("I'll add them to the products when I create them in Odoo."))
    return reply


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
        "If so, attach the factory's consumption list (material per piece), the material "
        "invoices, and their shipping and import duties bills. I'll work out what each "
        "product really costs. If not, just say no."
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
