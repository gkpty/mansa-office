"""Elizabeth's two readings: what the project manager reported, and how to recover a delay.

Claude reads; code decides. The project manager's words become proposed task
updates that refer only to tasks Elizabeth listed, and code checks every id
before a card is shown. Recovery options are advice for a person to choose:
nothing in Odoo changes because of them.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Literal

import anthropic
from pydantic import Field

from .reader import RefusedError
from .schemas import _Strict

logger = logging.getLogger(__name__)


class TaskUpdate(_Strict):
    project_id: int = Field(description="The project id from the list")
    task_id: int = Field(description="The task id from the list")
    state: Literal["done", "in_progress"] | None = Field(
        description="'done' when the work is finished, 'in_progress' when it started; "
        "null when the state doesn't change"
    )
    new_date: str | None = Field(
        description="A new day for the work to finish, as YYYY-MM-DD, only when the "
        'message gives or implies one ("mañana", "el viernes"); else null'
    )
    note: str = Field(
        description="What to record on the task, in Spanish, short and factual; empty when "
        "the state or date says it all"
    )
    photos: list[str] = Field(description="Names of the photos sent that show this task's work")
    quote: str = Field(description="The words of the message this update comes from")


class UpdateReading(_Strict):
    updates: list[TaskUpdate]
    questions: list[str] = Field(
        description="Short questions, in Spanish, for anything that could match more than "
        "one task or that you could not place. Empty when everything is clear"
    )


class RecoveryOption(_Strict):
    title: str = Field(description="The option in a few words")
    how: str = Field(description="What to do, concretely: which tasks, which vendor, which days")
    saves_days: float = Field(description="Days it should win back, roughly")
    cost: str = Field(description="What it costs: money, overtime, or 'none'")
    risk: str = Field(description="What could go wrong")


class RecoveryOptions(_Strict):
    cause: str = Field(description="Why the project is late, in one or two sentences")
    options: list[RecoveryOption] = Field(description="Two to four options, best first")


UPDATES = """\
You are Elizabeth, the project assistant at Mansa Furniture, which remodels and \
furnishes apartments in Panamá. The project manager tells you, in Spanish and \
informally, what happened on site. Turn the message into updates of the tasks \
listed below.

Rules:
- Use only project and task ids from the list. Never invent a task.
- One update per task. A task finished is state 'done'; started is 'in_progress'.
- A new date only when the message gives one; work it out from today's date.
- When a sentence could be several tasks (two projects with curtains, or \
"instalación" without saying of what), don't guess: ask in questions.
- Problems, measurements and what the client said go in the note.
- Photos: attach each to the task whose work it shows, by the words around it. \
If there is one update, all photos go to it.
"""

RECOVERY = """\
You are Elizabeth, the project assistant at Mansa Furniture, which remodels and \
furnishes apartments in Panamá. A project is heading past the end date promised \
to the client. You get its tasks, the chain of tasks that decides the end, and \
the days of delay.

Propose two to four ways to finish on time or lose fewer days: run tasks in \
parallel, add a crew, change vendor, resequence, work a weekend, hand over in \
parts. Each option must name the tasks it touches and be something the project \
manager can do this week. Be honest about cost and risk. You only advise: a \
person chooses, and the promised date is never changed by you.

Write the cause and the options in Spanish, the team's language: they are saved as \
notes in Odoo for the project manager. Name tasks by their names ("Cortinas / \
Manufactura"), never by their ids.
"""


async def _parse[T: _Strict](
    client: anthropic.AsyncAnthropic, model: str, system: str, text: str, schema: type[T]
) -> T:
    response = await client.beta.messages.parse(
        model=model,
        max_tokens=4000,
        system=system,
        messages=[{"role": "user", "content": text}],
        output_config={"effort": "medium"},
        output_format=schema,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )
    if response.stop_reason == "refusal":
        raise RefusedError(str(response.stop_details))
    parsed = response.parsed_output
    if parsed is None:
        raise ValueError("Claude returned no structured output.")
    logger.info(
        "%s in=%s out=%s",
        schema.__name__,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )
    return parsed


def open_tasks(snapshots: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The tasks the project manager might talk about: everything not done."""
    rows: list[dict[str, Any]] = []
    for project in snapshots:
        seen: set[int] = set()
        for group in ("late", "ready", "next_7_days", "critical"):
            for task in project.get(group, []):
                if task["id"] not in seen:
                    seen.add(task["id"])
                    rows.append({"project_id": project["id"], "project": project["name"], **task})
    return rows


async def read_updates(
    client: anthropic.AsyncAnthropic,
    *,
    model: str,
    message: str,
    tasks: list[dict[str, Any]],
    photos: list[str],
    today: str,
) -> UpdateReading:
    listing = [
        {
            "project_id": t["project_id"],
            "project": t["project"],
            "task_id": t["id"],
            "task": t["name"],
            "state": t["state"],
            "deadline": t.get("deadline"),
            "vendor": t.get("vendor"),
        }
        for t in tasks
    ]
    text = (
        f"Today is {today}.\n\nOpen tasks:\n{json.dumps(listing, ensure_ascii=False, indent=1)}"
        f"\n\nPhotos sent: {', '.join(photos) if photos else 'none'}"
        f"\n\nThe project manager's message:\n{message}"
    )
    return await _parse(client, model, UPDATES, text, UpdateReading)


async def recovery_options(
    client: anthropic.AsyncAnthropic, *, model: str, snapshot: dict[str, Any], today: str
) -> RecoveryOptions:
    keep = (
        "name",
        "promised_end",
        "forecast_end",
        "slip_days",
        "late",
        "critical",
        "ready",
        "next_7_days",
        "target_days",
    )
    text = f"Today is {today}.\n\nThe project:\n" + json.dumps(
        {k: snapshot.get(k) for k in keep}, ensure_ascii=False, indent=1
    )
    return await _parse(client, model, RECOVERY, text, RecoveryOptions)
