"""HTTP API of the agent service. The office app is its only caller for now."""

from __future__ import annotations

import asyncio
import copy
import datetime as dt
import hmac
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import asdict
from typing import Annotated, Any

import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from .api_models import ActionIn, ConversationOut, Health, RunOut
from .db import Conversation, Run, RunState, create_tables, make_engine, make_sessions
from .exchange_rates import ExchangeRates
from .google_drive import DriveClient, ProductPhotos
from .google_sheets import SheetsClient
from .notify import send_email
from .odoo.client import OdooClient
from .odoo.lookups import OdooLookups
from .projects import chat as projects_chat
from .projects import odoo_projects
from .projects.status import status_card, status_text
from .purchasing import materials_chat, order_chat
from .purchasing.intake import EmptySheet, file_kind, propose_plan
from .purchasing.purchasing_sheet import PurchasingSheet
from .purchasing.reminders import due_reminders
from .settings import Settings, get_settings

logger = logging.getLogger("mansa_agents")

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
TASKS = {("purchasing", "po-intake")}
CHAT_AGENTS = {"purchasing", "projects"}
AGENT_NAMES = {"purchasing": "Pablo", "projects": "Elizabeth"}
MAX_FILES = 12
REMINDER_EVERY = 3 * 60 * 60  # seconds between checks of the open orders
STATUS_EVERY = 15 * 60  # seconds between checks for Elizabeth's morning status


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    await create_tables(engine)
    app.state.sessions = make_sessions(engine)
    await _release_stuck_conversations()
    reminders = asyncio.create_task(_remind_forever())
    status = asyncio.create_task(_status_forever())
    yield
    reminders.cancel()
    status.cancel()
    await engine.dispose()


app = FastAPI(title="Mansa agent service", version="0.1.0", lifespan=lifespan)


def require_office(
    settings: Annotated[Settings, Depends(get_settings)],
    x_office_secret: Annotated[str | None, Header()] = None,
) -> None:
    expected = settings.office_shared_secret.get_secret_value()
    if not expected:
        raise HTTPException(503, "OFFICE_SHARED_SECRET is not set on the service.")
    if not x_office_secret or not hmac.compare_digest(x_office_secret, expected):
        raise HTTPException(401, "Unknown caller.")


@app.get("/health")
async def health() -> Health:
    return Health(ok=True)


async def _run_intake(run_id: str, filename: str, data: bytes) -> None:
    settings = get_settings()
    sessions = app.state.sessions
    try:
        async with OdooClient(
            settings.odoo_url,
            settings.odoo_api_key.get_secret_value(),
            settings.odoo_database or None,
        ) as odoo:
            result = await propose_plan(
                claude=settings.claude_client(),
                model=settings.claude_model,
                lookups=OdooLookups(odoo),
                sheet=EmptySheet(),
                filename=filename,
                data=data,
            )
        plan = jsonable_encoder(
            {
                "header": result.read.extraction.header,
                "vendor_id": result.vendor_id,
                "column_mappings": result.read.extraction.column_mappings,
                "notes": result.read.extraction.notes,
                **asdict(result.plan),
            }
        )
        usage = {
            "model": result.read.model,
            "input_tokens": result.read.input_tokens,
            "output_tokens": result.read.output_tokens,
        }
        async with sessions() as session:
            run = await session.get(Run, run_id)
            run.state, run.plan, run.usage = RunState.PROPOSED, plan, usage
            await session.commit()
    except Exception as error:  # the run records any failure instead of losing it
        logger.exception("run %s failed", run_id)
        async with sessions() as session:
            run = await session.get(Run, run_id)
            run.state, run.error = RunState.FAILED, f"{type(error).__name__}: {error}"
            await session.commit()


@app.post("/runs", status_code=202, dependencies=[Depends(require_office)])
async def start_run(
    background: BackgroundTasks,
    agent: Annotated[str, Form()],
    task: Annotated[str, Form()],
    file: Annotated[UploadFile, File()],
) -> RunOut:
    if (agent, task) not in TASKS:
        raise HTTPException(404, f"No task {task!r} for agent {agent!r}.")
    filename = file.filename or "upload"
    try:
        file_kind(filename)
    except ValueError as error:
        raise HTTPException(415, str(error)) from None
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Files over 25 MB are not accepted.")

    async with app.state.sessions() as session:
        run = Run(agent=agent, task=task, input_filename=filename)
        session.add(run)
        await session.commit()
        await session.refresh(run)
    background.add_task(_run_intake, run.id, filename, data)
    return RunOut.model_validate(run, from_attributes=True)


@app.get("/runs/{run_id}", dependencies=[Depends(require_office)])
async def get_run(run_id: str) -> RunOut:
    async with app.state.sessions() as session:
        run = await session.get(Run, run_id)
    if not run:
        raise HTTPException(404, "No such run.")
    return RunOut.model_validate(run, from_attributes=True)


# Conversations -------------------------------------------------------------------------

Job = Callable[[dict[str, Any], list[dict[str, Any]], Any], Awaitable[list[dict[str, Any]]]]


def _conversation_out(c: Conversation) -> ConversationOut:
    return ConversationOut(
        id=c.id,
        agent=c.agent,
        stage=str(c.state.get("stage", order_chat.Stage.START)),
        busy=c.busy,
        messages=c.messages,
        updated_at=c.updated_at,
    )


def _odoo_client(settings: Settings) -> OdooClient:
    return OdooClient(
        settings.odoo_url,
        settings.odoo_api_key.get_secret_value(),
        settings.odoo_database or None,
    )


@asynccontextmanager
async def _elizabeth_tools(settings: Settings) -> AsyncIterator[projects_chat.Tools]:
    """Elizabeth's connections for one turn: Claude and Odoo, opened when first needed."""
    async with AsyncExitStack() as stack:
        odoo: OdooClient | None = None

        async def open_odoo() -> OdooClient:
            nonlocal odoo
            if odoo is None:
                odoo = await stack.enter_async_context(_odoo_client(settings))
            return odoo

        yield projects_chat.Tools(
            claude=settings.claude_client(),
            model=settings.claude_model,
            odoo=open_odoo,
            odoo_url=settings.odoo_url.rstrip("/"),
        )


@asynccontextmanager
async def _agent_tools(agent: str, settings: Settings) -> AsyncIterator[Any]:
    tools = _elizabeth_tools if agent == "projects" else _tools
    async with tools(settings) as found:
        yield found


@asynccontextmanager
async def _tools(settings: Settings) -> AsyncIterator[order_chat.Tools]:
    """Pablo's connections for one turn. Odoo is opened only if the turn needs it."""
    async with AsyncExitStack() as stack:
        if not settings.google_service_account_file or not settings.purchasing_sheet_id:
            raise RuntimeError("GOOGLE_SERVICE_ACCOUNT_FILE and PURCHASING_SHEET_ID must be set.")
        sheets = await stack.enter_async_context(SheetsClient(settings.google_service_account_file))
        photos = None
        if settings.products_drive_folder_id:
            drive = await stack.enter_async_context(
                DriveClient(
                    settings.google_service_account_file,
                    subject=settings.google_drive_impersonate,
                )
            )
            photos = ProductPhotos(drive, settings.products_drive_folder_id)
        odoo: OdooClient | None = None

        async def open_odoo() -> OdooClient:
            nonlocal odoo
            if odoo is None:
                odoo = await stack.enter_async_context(
                    OdooClient(
                        settings.odoo_url,
                        settings.odoo_api_key.get_secret_value(),
                        settings.odoo_database or None,
                    )
                )
            return odoo

        yield order_chat.Tools(
            claude=settings.claude_client(),
            model=settings.claude_model,
            sheet=PurchasingSheet(sheets, settings.purchasing_sheet_id),
            odoo=open_odoo,
            odoo_url=settings.odoo_url.rstrip("/"),
            photos=photos,
            rates=ExchangeRates(await stack.enter_async_context(httpx.AsyncClient(timeout=15))),
        )


async def _run_turn(conversation_id: str, job: Job) -> None:
    """Run one of an agent's turns in the background and save what it says."""
    settings = get_settings()
    sessions = app.state.sessions
    async with sessions() as session:
        conversation = await session.get(Conversation, conversation_id)
        agent = conversation.agent
        state = copy.deepcopy(conversation.state)
        messages = copy.deepcopy(conversation.messages)
    try:
        async with _agent_tools(agent, settings) as tools:
            replies = await job(state, messages, tools)
    except Exception as error:  # the conversation records the failure instead of losing it
        logger.exception("conversation %s turn failed", conversation_id)
        replies = [
            order_chat.message(
                f"Something went wrong ({type(error).__name__}: {error}). Nothing after the "
                'last step I reported was written. Try again, or say "start over".'
            )
        ]
    async with sessions() as session:
        conversation = await session.get(Conversation, conversation_id)
        conversation.state = state
        conversation.messages = messages + replies
        conversation.busy = False
        await session.commit()


async def _begin_turn(
    conversation_id: str, user_message: dict[str, Any] | None = None
) -> Conversation:
    async with app.state.sessions() as session:
        conversation: Conversation | None = await session.get(Conversation, conversation_id)
        if conversation is None:
            raise HTTPException(404, "No such conversation.")
        if conversation.busy:
            name = AGENT_NAMES.get(conversation.agent, "The agent")
            raise HTTPException(409, f"{name} is still working on the last message.")
        conversation.busy = True
        if user_message:
            conversation.messages = [*conversation.messages, user_message]
        await session.commit()
        await session.refresh(conversation)
        return conversation


async def _release_stuck_conversations() -> None:
    """A restart drops turns in progress: say so instead of leaving them busy forever."""
    async with app.state.sessions() as session:
        result = await session.execute(select(Conversation).where(Conversation.busy.is_(True)))
        for conversation in result.scalars():
            conversation.busy = False
            conversation.messages = [
                *conversation.messages,
                order_chat.message(
                    "I was restarted while working on your last message. Send it again."
                ),
            ]
        await session.commit()


@app.post("/conversations", status_code=201, dependencies=[Depends(require_office)])
async def start_conversation(agent: Annotated[str, Form()]) -> ConversationOut:
    if agent not in CHAT_AGENTS:
        raise HTTPException(404, f"{agent!r} has no conversations yet.")
    async with app.state.sessions() as session:
        conversation = Conversation(
            agent=agent,
            state={"stage": order_chat.Stage.START},
            messages=(
                projects_chat.first_messages()
                if agent == "projects"
                else order_chat.first_messages()
            ),
        )
        session.add(conversation)
        await session.commit()
        await session.refresh(conversation)
    return _conversation_out(conversation)


@app.get("/conversations/{conversation_id}", dependencies=[Depends(require_office)])
async def get_conversation(conversation_id: str) -> ConversationOut:
    async with app.state.sessions() as session:
        conversation = await session.get(Conversation, conversation_id)
    if conversation is None:
        raise HTTPException(404, "No such conversation.")
    return _conversation_out(conversation)


@app.post(
    "/conversations/{conversation_id}/messages",
    status_code=202,
    dependencies=[Depends(require_office)],
)
async def send_message(
    conversation_id: str,
    background: BackgroundTasks,
    text: Annotated[str, Form()] = "",
    files: Annotated[list[UploadFile] | None, File()] = None,
) -> ConversationOut:
    text = text.strip()[:4000]
    uploads: list[tuple[str, bytes]] = []
    for upload in (files or [])[: MAX_FILES + 1]:
        name = upload.filename or "upload"
        try:
            file_kind(name)
        except ValueError as error:
            raise HTTPException(415, str(error)) from None
        data = await upload.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, f"{name} is over 25 MB.")
        uploads.append((name, data))
    if len(uploads) > MAX_FILES:
        raise HTTPException(413, f"Send at most {MAX_FILES} files at once.")
    if not text and not uploads:
        raise HTTPException(400, "The message is empty.")

    conversation = await _begin_turn(
        conversation_id,
        order_chat.message(text, sender="you", files=[name for name, _ in uploads]),
    )

    async def elizabeth(
        state: dict[str, Any], messages: list[dict[str, Any]], tools: projects_chat.Tools
    ) -> list[dict[str, Any]]:
        if uploads:
            return await projects_chat.on_files(state, uploads, tools, messages, text)
        return await projects_chat.on_text(state, text, tools, messages)

    async def job(
        state: dict[str, Any], messages: list[dict[str, Any]], tools: order_chat.Tools
    ) -> list[dict[str, Any]]:
        replies: list[dict[str, Any]] = []
        materials = state.get("stage") in order_chat.MATERIAL_STAGES
        if text and (not uploads or state.get("stage") == order_chat.Stage.START):
            replies += await order_chat.on_text(state, text, tools, messages)
        if uploads:
            # In the materials step the words sent with files are notes for the matching.
            replies += await order_chat.on_files(
                state, uploads, tools, messages, text if materials else ""
            )
        return replies

    background.add_task(
        _run_turn, conversation.id, elizabeth if conversation.agent == "projects" else job
    )
    return _conversation_out(conversation)


@app.post(
    "/conversations/{conversation_id}/actions",
    status_code=202,
    dependencies=[Depends(require_office)],
)
async def act(
    conversation_id: str, action: ActionIn, background: BackgroundTasks
) -> ConversationOut:
    labels = {
        "apply_fixes": f"Apply {len(action.accepted)} fix(es)",
        "continue": "Continue",
        "confirm_odoo": "Write to Odoo",
        "materials_answer": f"Answered {len(action.answers)} question(s)",
        "materials_recost": "Recalculate",
        "materials_confirm": "Looks right",
        "confirm_materials": "Write materials to Odoo",
        "confirm_po": "Create the draft purchase order",
        "landed_estimate": "Estimate the landed costs",
        "confirm_landed": "Write the landed costs to Odoo",
        "confirm_arrival": "Set the expected arrival",
        "confirm_photos": f"File {len(action.accepted)} photo(s)",
        "project_status": "Status",
        "confirm_updates": f"Write {len(action.accepted)} update(s) to Odoo",
        "confirm_project": "Create the project",
        "recovery": "Recovery options",
        "choose_option": "Choose this option",
        "list_orders": "Orders",
        "preview_order": f"Set up project {' '.join(action.accepted)}".strip(),
    }
    if action.type not in labels:
        raise HTTPException(400, f"Unknown action {action.type!r}.")
    said = labels[action.type]
    if action.type == "landed_estimate":
        given = [f"{k.replace('_', ' ')} {v:g}" for k, v in action.values.items() if v is not None]
        said = "Estimate with " + (", ".join(given) if given else "nothing filled in")
    if action.type == "materials_answer":
        notes = materials_chat.answer_notes([a.model_dump() for a in action.answers])
        said = "\n".join(n.replace("Q: ", "• ", 1).replace(" A: ", " → ", 1) for n in notes)
    conversation = await _begin_turn(
        conversation_id, order_chat.message(said or labels[action.type], sender="you")
    )

    async def job(
        state: dict[str, Any], messages: list[dict[str, Any]], tools: Any
    ) -> list[dict[str, Any]]:
        if conversation.agent == "projects":
            return await projects_chat.on_action(state, messages, action.model_dump(), tools)
        return await order_chat.on_action(state, messages, action.model_dump(), tools)

    background.add_task(_run_turn, conversation.id, job)
    return _conversation_out(conversation)


# Reminders ------------------------------------------------------------------------------


async def _remind_forever() -> None:
    while True:
        try:
            await send_reminders(dt.date.today())
        except Exception:  # a failed check must not stop the next one
            logger.exception("reminder check failed")
        await asyncio.sleep(REMINDER_EVERY)


async def send_reminders(today: dt.date) -> int:
    """Post what is due in each order's chat, and email it when email is set up."""
    settings = get_settings()
    sent = 0
    async with app.state.sessions() as session:
        result = await session.execute(
            select(Conversation).where(Conversation.agent == "purchasing")
        )
        open_orders = [c for c in result.scalars() if c.state.get("po") and not c.busy]
    for conversation in open_orders:
        state = copy.deepcopy(conversation.state)
        await _refresh_order(settings, state)
        due = due_reminders(state, today)
        if not due:
            continue
        async with app.state.sessions() as session:
            fresh = await session.get(Conversation, conversation.id)
            if fresh is None or fresh.busy:
                continue
            fresh.state = {
                **fresh.state,
                "po": state["po"],
                "shipment": state.get("shipment", {}),
                "reminders_sent": [*state.get("reminders_sent", []), *(r.key for r in due)],
            }
            fresh.messages = [
                *fresh.messages,
                *(order_chat.message(f"Reminder: {r.text}") for r in due),
            ]
            await session.commit()
        link = f"{settings.office_url.rstrip('/')}/?agent=purchasing&conversation={conversation.id}"
        for r in due:
            await send_email(
                settings, f"Pablo: {state['po']['name']}", f"{r.text}\n\nOpen the chat: {link}"
            )
        sent += len(due)
    return sent


async def _refresh_order(settings: Settings, state: dict[str, Any]) -> None:
    """The order's state and whether it was received, from Odoo; left as is if Odoo fails."""
    from .purchasing.shipment import landed_target, order_record

    try:
        async with OdooClient(
            settings.odoo_url,
            settings.odoo_api_key.get_secret_value(),
            settings.odoo_database or None,
        ) as odoo:
            po = await order_record(odoo, state["po"]["id"])
            if po is None:
                return
            state["po"]["state"] = po["state"]
            if (await landed_target(odoo, po)).received:
                state.setdefault("shipment", {})["arrived"] = True
    except Exception:
        logger.warning("could not read %s from Odoo for reminders", state["po"].get("name"))


# Elizabeth's morning status -------------------------------------------------------------


async def _status_forever() -> None:
    while True:
        try:
            await send_project_status(dt.datetime.now(dt.UTC))
        except Exception:  # a failed check must not stop the next one
            logger.exception("project status check failed")
        await asyncio.sleep(STATUS_EVERY)


async def send_project_status(now: dt.datetime) -> bool:
    """Once a day, from the set hour in Panamá: post the project status in
    Elizabeth's latest conversation and email it. True when posted."""
    settings = get_settings()
    local = now.astimezone(projects_chat.PANAMA)
    if local.hour < settings.projects_status_hour or not settings.odoo_url:
        return False
    day = local.date().isoformat()
    async with app.state.sessions() as session:
        result = await session.execute(
            select(Conversation)
            .where(Conversation.agent == "projects")
            .order_by(Conversation.updated_at.desc())
            .limit(1)
        )
        conversation = result.scalars().first()
        if conversation is None:
            conversation = Conversation(
                agent="projects", state={"stage": "start"}, messages=projects_chat.first_messages()
            )
            session.add(conversation)
            await session.commit()
            await session.refresh(conversation)
    if conversation.busy or conversation.state.get("status_sent") == day:
        return False
    async with _elizabeth_tools(settings) as tools:
        odoo = await tools.odoo()
        try:
            await odoo_projects.require_module(odoo)
        except odoo_projects.ModuleMissingError:
            logger.warning("morning status skipped: %s isn't installed", odoo_projects.MODULE)
            return False
        snaps = await odoo_projects.snapshots(odoo)
    posted = []
    if snaps:
        head = status_text(snaps).split("\n", 1)[0]
        posted.append(
            order_chat.message(
                f"Good morning. {head}", card=status_card(snaps, settings.odoo_url.rstrip("/"))
            )
        )
    async with app.state.sessions() as session:
        fresh = await session.get(Conversation, conversation.id)
        if fresh is None or fresh.busy:
            return False
        fresh.state = {**fresh.state, "status_sent": day}
        fresh.messages = [*fresh.messages, *posted]
        await session.commit()
    if snaps:
        link = f"{settings.office_url.rstrip('/')}/?agent=projects&conversation={conversation.id}"
        await send_email(
            settings,
            f"Elizabeth: projects on {day}",
            f"{status_text(snaps)}\n\nOpen the chat: {link}",
            to=settings.projects_email_to or None,
        )
    return bool(posted)
