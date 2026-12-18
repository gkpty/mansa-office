"""HTTP API of the agent service. The office app is its only caller for now."""

from __future__ import annotations

import copy
import hmac
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import asdict
from typing import Annotated, Any

from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select

from .api_models import ActionIn, ConversationOut, Health, RunOut
from .db import Conversation, Run, RunState, create_tables, make_engine, make_sessions
from .google_drive import DriveClient, ProductPhotos
from .google_sheets import SheetsClient
from .odoo.client import OdooClient
from .odoo.lookups import OdooLookups
from .purchasing import order_chat
from .purchasing.intake import EmptySheet, file_kind, propose_plan
from .purchasing.purchasing_sheet import PurchasingSheet
from .settings import Settings, get_settings

logger = logging.getLogger("mansa_agents")

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
TASKS = {("purchasing", "po-intake")}
CHAT_AGENTS = {"purchasing"}
MAX_FILES = 6


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    await create_tables(engine)
    app.state.sessions = make_sessions(engine)
    await _release_stuck_conversations()
    yield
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

Job = Callable[
    [dict[str, Any], list[dict[str, Any]], order_chat.Tools], Awaitable[list[dict[str, Any]]]
]


def _conversation_out(c: Conversation) -> ConversationOut:
    return ConversationOut(
        id=c.id,
        agent=c.agent,
        stage=str(c.state.get("stage", order_chat.Stage.START)),
        busy=c.busy,
        messages=c.messages,
        updated_at=c.updated_at,
    )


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
                DriveClient(settings.google_service_account_file)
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
        )


async def _run_turn(conversation_id: str, job: Job) -> None:
    """Run one of Pablo's turns in the background and save what he says."""
    settings = get_settings()
    sessions = app.state.sessions
    async with sessions() as session:
        conversation = await session.get(Conversation, conversation_id)
        state = copy.deepcopy(conversation.state)
        messages = copy.deepcopy(conversation.messages)
    try:
        async with _tools(settings) as tools:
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
            raise HTTPException(409, "Pablo is still working on the last message.")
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
            messages=order_chat.first_messages(),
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

    async def job(
        state: dict[str, Any], messages: list[dict[str, Any]], tools: order_chat.Tools
    ) -> list[dict[str, Any]]:
        replies: list[dict[str, Any]] = []
        if text and (not uploads or state.get("stage") == order_chat.Stage.START):
            replies += await order_chat.on_text(state, text, tools)
        if uploads:
            replies += await order_chat.on_files(state, uploads, tools)
        return replies

    background.add_task(_run_turn, conversation.id, job)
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
    }
    if action.type not in labels:
        raise HTTPException(400, f"Unknown action {action.type!r}.")
    conversation = await _begin_turn(
        conversation_id, order_chat.message(labels[action.type], sender="you")
    )

    async def job(
        state: dict[str, Any], messages: list[dict[str, Any]], tools: order_chat.Tools
    ) -> list[dict[str, Any]]:
        return await order_chat.on_action(state, messages, action.model_dump(), tools)

    background.add_task(_run_turn, conversation.id, job)
    return _conversation_out(conversation)
