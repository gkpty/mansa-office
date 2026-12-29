"""Elizabeth's conversation: project status, site updates, new projects and delays.

The project manager (or Gabriel) talks to her in the office app:

- "estado" shows every active project, its forecast end against the promised
  one, and what is late, ready or coming this week.
- "órdenes" lists recent sales orders with no project, those with work on site
  first; "Set up project" on one previews it.
- Anything else is read as a site update: Claude turns it into task updates,
  Elizabeth shows them on a card, and they are written to Odoo only for the
  rows the person keeps ticked. Photos sent with it go on the tasks' notes.
- An order number (S01371) previews the project the order would get; for a
  confirmed order the person confirms and the module creates it.
- On a late project, "Recovery options" asks Claude for ways to win back the
  days. Choosing one records it on the project with a to-do for the project
  manager. Dates and scope never change from here.

Every turn first checks that Odoo has the mansa_projects module, and says so
plainly when it doesn't.

As with Pablo, Claude reads and code decides: every task id Claude returns is
checked against the tasks Elizabeth sent it, and Odoo checks them again.
"""

from __future__ import annotations

import base64
import re
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import anthropic

from ..claude.projects import open_tasks, read_updates, recovery_options
from ..files.images import optimise_photo
from ..purchasing.order_chat import close_cards, message
from . import odoo_projects as op
from .status import short, status_card, status_text, verdict

PANAMA = ZoneInfo("America/Panama")
ORDER = re.compile(r"\bS\d{4,}\b", re.IGNORECASE)
STATUS_WORDS = ("estado", "status", "resumen", "como van", "cómo van", "como vamos", "cómo vamos")
ORDER_WORDS = (
    "nuevo proyecto",
    "proyecto nuevo",
    "new project",
    "crear proyecto",
    "potencial",
    "potential",
    "ordenes",
    "órdenes",
    "orders",
    "pedidos",
    "cotizaciones",
)
PHOTO_SUFFIXES = (".jpg", ".jpeg", ".png")
MAX_PHOTOS = 12
# A new finishing date means the end of that working day: 18:00 in Panamá.
END_OF_DAY_UTC = "23:00:00"

GREETING = (
    "Hi, I'm Elizabeth. I keep Mansa's projects on their dates. You can ask me:\n"
    '• "estado": where every project stands.\n'
    '• "órdenes": sales orders that could become projects, to set one up.\n'
    "• Or tell me what happened on site, with photos, and I'll update the tasks."
)
MISSING = (
    "I can't work yet: the Mansa Projects module (mansa_projects) isn't installed in this "
    "Odoo ({url}). Install it there, then ask me again."
)


@dataclass
class Tools:
    """What Elizabeth works with. Built per turn so credentials are read when needed."""

    claude: anthropic.AsyncAnthropic
    model: str
    odoo: Callable[[], Awaitable[op.Odoo]]
    odoo_url: str
    checked: bool = False


async def _odoo(tools: Tools) -> op.Odoo:
    """Odoo, once the module Elizabeth needs is known to be there."""
    odoo = await tools.odoo()
    if not tools.checked:
        await op.require_module(odoo)
        tools.checked = True
    return odoo


def first_messages() -> list[dict[str, Any]]:
    return [message(GREETING)]


def today() -> str:
    return datetime.now(PANAMA).date().isoformat()


# Status ------------------------------------------------------------------------------


async def status_messages(tools: Tools) -> list[dict[str, Any]]:
    """Raises ModuleMissingError when Odoo lacks the module."""
    snaps = await op.snapshots(await _odoo(tools))
    if not snaps:
        return [message(status_text(snaps))]
    head = status_text(snaps).split("\n", 1)[0]
    return [message(head, card=status_card(snaps, tools.odoo_url))]


# Messages ----------------------------------------------------------------------------


def _missing(tools: Tools) -> list[dict[str, Any]]:
    return [message(MISSING.format(url=tools.odoo_url))]


async def on_text(
    state: dict[str, Any], text: str, tools: Tools, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    try:
        return await _on_text(state, text, tools, messages)
    except op.ModuleMissingError:
        return _missing(tools)


async def _on_text(
    state: dict[str, Any], text: str, tools: Tools, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    found = ORDER.search(text)
    if found:
        return await _preview(state, found.group(0).upper(), tools, messages)
    lowered = text.lower()
    if any(w in lowered for w in ORDER_WORDS):
        return await _orders_list(tools)
    if any(w in lowered for w in STATUS_WORDS) and len(text) < 60:
        return await status_messages(tools)
    return await _read_updates(state, text, tools, messages)


async def on_files(
    state: dict[str, Any],
    uploads: list[tuple[str, bytes]],
    tools: Tools,
    messages: list[dict[str, Any]],
    text: str,
) -> list[dict[str, Any]]:
    photos = [(n, d) for n, d in uploads if n.lower().endswith(PHOTO_SUFFIXES)]
    replies: list[dict[str, Any]] = []
    if len(photos) < len(uploads):
        replies.append(
            message("I take photos (JPEG or PNG) with site updates; I left the other files.")
        )
    kept = state.setdefault("photos", {})
    for name, data in photos[: MAX_PHOTOS - len(kept)]:
        kept[name] = base64.b64encode(optimise_photo(data)).decode("ascii")
    if text:
        try:
            return replies + await _read_updates(state, text, tools, messages)
        except op.ModuleMissingError:
            return replies + _missing(tools)
    if photos:
        replies.append(
            message(
                f"Got {len(photos)} photo{'s' if len(photos) != 1 else ''}. Tell me what they "
                "show (which project and task) and I'll put them on the tasks with the update."
            )
        )
    return replies


async def _read_updates(
    state: dict[str, Any], text: str, tools: Tools, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    snaps = await op.snapshots(await _odoo(tools))
    tasks = open_tasks(snaps)
    if not tasks:
        return [message("There are no open tasks in the active projects to update.")]
    photos = sorted(state.get("photos", {}))
    reading = await read_updates(
        tools.claude, model=tools.model, message=text, tasks=tasks, photos=photos, today=today()
    )
    known = {(t["project_id"], t["id"]): t for t in tasks}
    items: list[dict[str, Any]] = []
    for u in reading.updates:
        task = known.get((u.project_id, u.task_id))
        if task is None:
            continue  # Claude named a task Elizabeth didn't list: never written
        changes = []
        if u.state:
            changes.append("done" if u.state == "done" else "started")
        if u.new_date:
            changes.append(f"finishes {u.new_date}")
        items.append(
            {
                "id": str(u.task_id),
                "project_id": u.project_id,
                "project": task["project"],
                "task_id": u.task_id,
                "task": short(task),
                "state": u.state,
                "new_date": u.new_date,
                "note": u.note,
                "photos": [p for p in u.photos if p in state.get("photos", {})],
                "change": ", ".join(changes) or "note",
                "quote": u.quote,
            }
        )
    replies: list[dict[str, Any]] = []
    if items:
        close_cards(messages, "task_updates", outcome="replaced")
        state["updates"] = items
        replies.append(
            message(
                f"I read {len(items)} update{'s' if len(items) != 1 else ''}. Untick any I got "
                "wrong, then write them to Odoo.",
                card={"type": "task_updates", "open": True, "items": items},
            )
        )
    if reading.questions:
        replies.append(message("\n".join(f"• {q}" for q in reading.questions)))
    if not replies:
        replies.append(
            message("I couldn't match that to a task. Which project and task is it about?")
        )
    return replies


async def _orders_list(tools: Tools) -> list[dict[str, Any]]:
    orders = await op.potential_projects(await _odoo(tools))
    if not orders:
        return [message("Every recent sales order already has its project.")]
    ready = sum(1 for o in orders if o["confirmed"] and o["work_products"])
    text = "Sales orders from the last 90 days without a project, the ones with work on site first."
    if ready:
        text += f" {ready} confirmed with work on site: press Set up project to see the plan."
    return [message(text, card={"type": "project_orders", "orders": orders})]


async def _preview(
    state: dict[str, Any], name: str, tools: Tools, messages: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    odoo = await _odoo(tools)
    order = await op.find_order(odoo, name)
    if order is None:
        return [message(f"I can't find the order {name} in Odoo.")]
    preview = await op.preview(odoo, order["id"])
    notes = []
    if preview["has_project"]:
        notes.append(f"{name} already has its project.")
    confirmed = preview["state"] == "sale"
    if not confirmed:
        notes.append("It's still a quotation. Confirm it in Odoo first, then set up its project.")
    if not preview["start"]:
        notes.append(
            "It has no Fecha de inicio, so the tasks won't get dates. Set it on the order in "
            "Odoo first, then send me the number again."
        )
    if preview["unkeyed_products"]:
        notes.append(
            "These products have no task key, so no task covers them: "
            + ", ".join(preview["unkeyed_products"])
            + ". Add the key to their category in Odoo if they need work on site."
        )
    if preview.get("over_days"):
        notes.append(
            f"The plan on site takes {preview['span_days']:g} days, {preview['over_days']:g} more "
            f"than the {preview['target_days']} promised."
        )
    close_cards(messages, "project_preview", outcome="replaced")
    state["preview"] = preview
    text = f"Here's the project {name} would get." + ("\n" + "\n".join(notes) if notes else "")
    return [
        message(
            text,
            card={
                "type": "project_preview",
                "open": confirmed and not preview["has_project"],
                **preview,
            },
        )
    ]


# Buttons -----------------------------------------------------------------------------


async def on_action(
    state: dict[str, Any], messages: list[dict[str, Any]], action: dict[str, Any], tools: Tools
) -> list[dict[str, Any]]:
    try:
        return await _on_action(state, messages, action, tools)
    except op.ModuleMissingError:
        return _missing(tools)


async def _on_action(
    state: dict[str, Any], messages: list[dict[str, Any]], action: dict[str, Any], tools: Tools
) -> list[dict[str, Any]]:
    kind = action["type"]
    if kind == "list_orders":
        return await _orders_list(tools)
    if kind == "preview_order":
        names = action.get("accepted") or []
        if not names or not ORDER.fullmatch(names[0]):
            return [message("Which order?")]
        return await _preview(state, names[0].upper(), tools, messages)
    if kind == "project_status":
        return await status_messages(tools)
    if kind == "confirm_updates":
        return await _write_updates(state, messages, set(action.get("accepted", [])), tools)
    if kind == "confirm_project":
        return await _create_project(state, messages, tools)
    if kind == "recovery":
        return await _recovery(state, messages, action.get("accepted", []), tools)
    if kind == "choose_option":
        return await _choose(state, messages, action.get("accepted", []), tools)
    return [message(f"I don't know the action {kind!r}.")]


async def _write_updates(
    state: dict[str, Any], messages: list[dict[str, Any]], accepted: set[str], tools: Tools
) -> list[dict[str, Any]]:
    items = [i for i in state.get("updates", []) if i["id"] in accepted]
    if not items:
        close_cards(messages, "task_updates", outcome="discarded")
        state.pop("updates", None)
        return [message("Nothing written.")]
    photos = state.get("photos", {})
    by_project: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for i in items:
        by_project[i["project_id"]].append(
            {
                "task_id": i["task_id"],
                "state": i["state"],
                "date_deadline": f"{i['new_date']} {END_OF_DAY_UTC}" if i["new_date"] else None,
                "note": i["note"],
                "attachments": [
                    {"name": p, "datas": photos[p]} for p in i["photos"] if p in photos
                ],
            }
        )
    odoo = await _odoo(tools)
    for project_id, updates in by_project.items():
        await op.apply_updates(odoo, project_id, updates)
    close_cards(messages, "task_updates", outcome="written")
    used = {p for i in items for p in i["photos"]}
    state["photos"] = {k: v for k, v in photos.items() if k not in used}
    state.pop("updates", None)
    snaps = await op.snapshots(odoo, list(by_project))
    lines = [f"Written to Odoo: {len(items)} task update{'s' if len(items) != 1 else ''}."]
    lines += [verdict(p) for p in snaps]
    return [message("\n".join(lines))]


async def _create_project(
    state: dict[str, Any], messages: list[dict[str, Any]], tools: Tools
) -> list[dict[str, Any]]:
    preview = state.get("preview")
    if not preview:
        return [message("Send me the order number first.")]
    if preview["state"] != "sale":
        return [message(f"{preview['order']} is still a quotation. Confirm it in Odoo first.")]
    odoo = await _odoo(tools)
    project_id = await op.create_project(odoo, preview["order_id"])
    close_cards(messages, "project_preview", outcome="created")
    state.pop("preview", None)
    snaps = await op.snapshots(odoo, [project_id])
    text = f"Created the project for {preview['order']}: {tools.odoo_url}/odoo/project/{project_id}"
    if snaps:
        text += "\n" + verdict(snaps[0])
    text += (
        "\nIn Odoo, check the tasks and set a vendor on each one that needs a contractor: "
        "that drafts their purchase order and, once the task has dates, invites them."
    )
    return [message(text)]


async def _recovery(
    state: dict[str, Any], messages: list[dict[str, Any]], accepted: list[str], tools: Tools
) -> list[dict[str, Any]]:
    if not accepted:
        return [message("Which project?")]
    project_id = int(accepted[0])
    snaps = await op.snapshots(await _odoo(tools), [project_id])
    if not snaps:
        return [message("I can't find that project.")]
    snap = snaps[0]
    if not (snap.get("slip_days") or 0) > 0:
        return [message(f"{snap['name']} is heading for the promised date. Nothing to recover.")]
    found = await recovery_options(tools.claude, model=tools.model, snapshot=snap, today=today())
    options = [{"id": str(n), **o.model_dump()} for n, o in enumerate(found.options, 1)]
    close_cards(messages, "recovery_options", outcome="replaced")
    state["recovery"] = {"project_id": project_id, "project": snap["name"], "options": options}
    return [
        message(
            f"{snap['name']} is {snap['slip_days']} days behind. {found.cause}",
            card={
                "type": "recovery_options",
                "open": True,
                "project_id": project_id,
                "project": snap["name"],
                "slip_days": snap["slip_days"],
                "cause": found.cause,
                "options": options,
            },
        )
    ]


async def _choose(
    state: dict[str, Any], messages: list[dict[str, Any]], accepted: list[str], tools: Tools
) -> list[dict[str, Any]]:
    recovery = state.get("recovery")
    chosen = next((o for o in (recovery or {}).get("options", []) if o["id"] in accepted), None)
    if not recovery or not chosen:
        return [message("Pick one of the options first.")]
    details = (
        f"<p>{chosen['how']}</p><p>Gana: ~{chosen['saves_days']:g} días · "
        f"Costo: {chosen['cost']} · Riesgo: {chosen['risk']}</p>"
    )
    await op.record_decision(
        await _odoo(tools),
        recovery["project_id"],
        f"Plan de recuperación: {chosen['title']}",
        details,
    )
    close_cards(messages, "recovery_options", outcome="chosen", chosen=chosen["id"])
    state.pop("recovery", None)
    return [
        message(
            f"Recorded on {recovery['project']}: {chosen['title']}, with a to-do for the project "
            "manager. No dates were changed: when the tasks move, tell me and I'll update them."
        )
    ]
