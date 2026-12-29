"""Elizabeth's conversation, with the Mansa Projects module's Odoo methods faked."""

from __future__ import annotations

import base64
import datetime as dt
import io
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from mansa_agents.claude.projects import RecoveryOption, RecoveryOptions, TaskUpdate, UpdateReading
from mansa_agents.projects import chat
from mansa_agents.projects.status import status_text, verdict
from mansa_agents.settings import get_settings

HEADERS = {"X-Office-Secret": "s3cret"}


def task(
    id_: int, name: str, state: str = "01_in_progress", deadline: str | None = None
) -> dict[str, Any]:
    return {
        "id": id_,
        "name": f"S01371 – Ana / {name}",
        "state": state,
        "stage": "Por programar",
        "start": None,
        "deadline": deadline,
        "vendor": None,
        "assignees": [],
        "purchase_order": None,
    }


SNAPSHOT = {
    "id": 5,
    "name": "S01371 – Ana",
    "order": "S01371",
    "customer": "Ana",
    "address": "Calle 50",
    "start": "2027-01-04",
    "end": "2027-01-18",
    "target_days": 14,
    "health": "late",
    "progress": {"done": 3, "total": 20},
    "promised_end": "2027-01-18",
    "forecast_end": "2027-01-22",
    "slip_days": 4,
    "late": [task(11, "Cortinas / Manufactura", deadline="2027-01-10 23:00:00")],
    "ready": [task(12, "Aires acondicionados / Instalación")],
    "unscheduled": [],
    "next_7_days": [task(13, "Mobiliario Mansa / Entrega")],
    "critical": [task(11, "Cortinas / Manufactura"), task(14, "Acta de entrega")],
    "open_activities": [],
}


class FakeProjects:
    """The mansa_projects methods Elizabeth calls, recording what she sends."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, Any]]] = []
        self.installed = True

    async def search_read(
        self, model: str, domain: list[Any], fields: list[str], **params: Any
    ) -> list[dict[str, Any]]:
        if model == "ir.module.module":
            assert ["name", "=", "mansa_projects"] in domain
            return [{"id": 1}] if self.installed else []
        if model == "project.project":
            return [{"id": 5}]
        if model == "sale.order":
            if ["name", "=ilike", "S01400"] in domain:
                return [
                    {
                        "id": 40,
                        "name": "S01400",
                        "partner_id": [9, "Luis"],
                        "amount_total": 9000,
                        "mansa_start_date": "2027-02-01",
                        "mansa_target_days": 14,
                    }
                ]
            return []
        raise AssertionError(model)

    async def call(self, model: str, method: str, **params: Any) -> Any:
        self.calls.append((model, method, params))
        if method == "mansa_snapshot":
            return (
                [SNAPSHOT]
                if 5 in params["ids"]
                else [{**SNAPSHOT, "id": params["ids"][0], "slip_days": 0}]
            )
        if method == "mansa_preview_project":
            return {
                "order": "S01400",
                "order_id": 40,
                "customer": "Luis",
                "state": "sale",
                "has_project": False,
                "start": "2027-02-01",
                "target_days": 14,
                "kept": [{"name": "Cortinas", "tasks": 4}],
                "removed": ["Panelados"],
                "unkeyed_products": ["Lámpara"],
                "task_count": 12,
                "span_days": 16.5,
                "end": "2027-02-17",
                "over_days": 2.5,
            }
        if method == "mansa_potential_projects":
            return [
                {
                    "id": 40,
                    "name": "S01400",
                    "customer": "Luis",
                    "state": "sale",
                    "confirmed": True,
                    "amount": 9000.0,
                    "currency": "USD",
                    "date": "2027-01-20",
                    "start": "2027-02-01",
                    "work_products": 3,
                },
                {
                    "id": 41,
                    "name": "S01401",
                    "customer": "Marta",
                    "state": "sent",
                    "confirmed": False,
                    "amount": 4000.0,
                    "currency": "USD",
                    "date": "2027-01-22",
                    "start": None,
                    "work_products": 1,
                },
            ]
        if method == "action_mansa_create_project":
            return {"type": "ir.actions.act_window", "res_model": "project.project", "res_id": 77}
        if method == "mansa_apply_updates":
            return [{"task_id": u["task_id"], "changed": []} for u in params["updates"]]
        if method == "mansa_record_decision":
            return 501
        raise AssertionError(method)

    def sent(self, method: str) -> list[dict[str, Any]]:
        return [p for _m, name, p in self.calls if name == method]


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("OFFICE_SHARED_SECRET", "s3cret")
    monkeypatch.setenv("ODOO_URL", "https://odoo")
    monkeypatch.setenv("ODOO_API_KEY", "x")
    get_settings.cache_clear()
    from mansa_agents import main

    odoo = FakeProjects()

    @asynccontextmanager
    async def tools(settings: Any) -> AsyncIterator[chat.Tools]:
        async def open_odoo() -> FakeProjects:
            return odoo

        yield chat.Tools(None, "test", open_odoo, "https://odoo")  # type: ignore[arg-type]  # no Claude in tests

    monkeypatch.setattr(main, "_elizabeth_tools", tools)
    with TestClient(main.app) as test_client:
        test_client.odoo = odoo  # type: ignore[attr-defined]
        yield test_client
    get_settings.cache_clear()


def start(client: TestClient) -> str:
    r = client.post("/conversations", data={"agent": "projects"}, headers=HEADERS)
    assert r.status_code == 201
    assert r.json()["messages"][0]["text"].startswith("Hi, I'm Elizabeth")
    return str(r.json()["id"])


def say(
    client: TestClient, cid: str, text: str, files: list[tuple[str, bytes]] | None = None
) -> list[dict[str, Any]]:
    upload = [("files", (n, d)) for n, d in files or []]
    r = client.post(
        f"/conversations/{cid}/messages", data={"text": text}, files=upload or None, headers=HEADERS
    )
    assert r.status_code == 202, r.text
    return list(client.get(f"/conversations/{cid}", headers=HEADERS).json()["messages"])


def press(
    client: TestClient, cid: str, kind: str, accepted: list[str] | None = None
) -> list[dict[str, Any]]:
    r = client.post(
        f"/conversations/{cid}/actions",
        json={"type": kind, "accepted": accepted or []},
        headers=HEADERS,
    )
    assert r.status_code == 202, r.text
    return list(client.get(f"/conversations/{cid}", headers=HEADERS).json()["messages"])


def jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(out, "JPEG")
    return out.getvalue()


def test_status_card(client: TestClient) -> None:
    cid = start(client)
    last = say(client, cid, "estado")[-1]
    assert last["text"] == "1 active project, 1 behind."
    card = last["card"]
    assert card["type"] == "project_status"
    project = card["projects"][0]
    assert project["slip_days"] == 4
    assert project["late"] == ["Cortinas / Manufactura"]
    assert project["url"] == "https://odoo/odoo/project/5"


def test_site_update_is_confirmed_then_written(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    seen: dict[str, Any] = {}

    async def fake_read(claude: Any, **kwargs: Any) -> UpdateReading:
        seen.update(kwargs)
        return UpdateReading(
            updates=[
                TaskUpdate(
                    project_id=5,
                    task_id=12,
                    state="done",
                    new_date=None,
                    note="Equipos probados",
                    photos=["sala.jpg"],
                    quote="aires listos",
                ),
                TaskUpdate(
                    project_id=5,
                    task_id=11,
                    state=None,
                    new_date="2027-01-14",
                    note="El taller se atrasó",
                    photos=[],
                    quote="cortinas el jueves",
                ),
                TaskUpdate(
                    project_id=5,
                    task_id=999,
                    state="done",
                    new_date=None,
                    note="",
                    photos=[],
                    quote="algo",
                ),  # not a listed task
            ],
            questions=["¿Las cortinas de la sala o de la recámara?"],
        )

    monkeypatch.setattr(chat, "read_updates", fake_read)
    cid = start(client)
    messages = say(client, cid, "aires listos, cortinas el jueves", [("sala.jpg", jpeg())])
    assert seen["photos"] == ["sala.jpg"]
    card = messages[-2]["card"]
    assert card["type"] == "task_updates"
    assert [i["task_id"] for i in card["items"]] == [12, 11]
    assert card["items"][0]["change"] == "done"
    assert card["items"][1]["change"] == "finishes 2027-01-14"
    assert messages[-1]["text"].startswith("• ¿Las cortinas")
    odoo = client.odoo  # type: ignore[attr-defined]
    assert not odoo.sent("mansa_apply_updates")  # nothing before the button

    after = press(client, cid, "confirm_updates", ["12"])
    [sent] = odoo.sent("mansa_apply_updates")
    assert sent["ids"] == [5]
    [update] = sent["updates"]
    assert update["task_id"] == 12 and update["state"] == "done"
    assert update["attachments"][0]["name"] == "sala.jpg"
    assert base64.b64decode(update["attachments"][0]["datas"])[:2] == b"\xff\xd8"
    assert after[-1]["text"].startswith("Written to Odoo: 1 task update.")
    assert any(m.get("card", {}) and m["card"].get("outcome") == "written" for m in after)


def test_new_project_from_order(client: TestClient) -> None:
    cid = start(client)
    last = say(client, cid, "proyecto para S01400")[-1]
    card = last["card"]
    assert card["type"] == "project_preview" and card["open"]
    assert "Lámpara" in last["text"]
    assert "16.5 days, 2.5 more" in last["text"]
    odoo = client.odoo  # type: ignore[attr-defined]
    assert not odoo.sent("action_mansa_create_project")
    done = press(client, cid, "confirm_project")[-1]
    assert odoo.sent("action_mansa_create_project")[0]["ids"] == [40]
    assert "https://odoo/odoo/project/77" in done["text"]


def test_recovery_options_are_recorded_not_applied(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    async def fake_options(claude: Any, **kwargs: Any) -> RecoveryOptions:
        return RecoveryOptions(
            cause="Las cortinas salen del taller 4 días tarde.",
            options=[
                RecoveryOption(
                    title="Instalar por partes",
                    how="Sala primero, recámaras después",
                    saves_days=3,
                    cost="none",
                    risk="Dos visitas",
                ),
                RecoveryOption(
                    title="Otro taller",
                    how="Mover la recámara a Taller B",
                    saves_days=4,
                    cost="$300",
                    risk="Tela distinta",
                ),
            ],
        )

    monkeypatch.setattr(chat, "recovery_options", fake_options)
    cid = start(client)
    last = press(client, cid, "recovery", ["5"])[-1]
    assert last["card"]["type"] == "recovery_options"
    assert len(last["card"]["options"]) == 2
    done = press(client, cid, "choose_option", ["2"])[-1]
    odoo = client.odoo  # type: ignore[attr-defined]
    [decision] = odoo.sent("mansa_record_decision")
    assert decision["summary"] == "Plan de recuperación: Otro taller"
    assert not odoo.sent("mansa_apply_updates")
    assert "No dates were changed" in done["text"]


def test_morning_status_is_posted_once_a_day(client: TestClient) -> None:
    from mansa_agents import main

    portal = client.portal
    assert portal is not None
    early = dt.datetime(2027, 1, 12, 11, 0, tzinfo=dt.UTC)  # 06:00 in Panamá
    assert portal.call(main.send_project_status, early) is False
    morning = dt.datetime(2027, 1, 12, 13, 0, tzinfo=dt.UTC)  # 08:00
    assert portal.call(main.send_project_status, morning) is True
    assert portal.call(main.send_project_status, morning) is False


def test_status_text() -> None:
    assert verdict(SNAPSHOT) == (
        "S01371 – Ana: late, 3 of 20 tasks done, heading for 22 Jan, promised 18 Jan (4 days late)."
    )
    text = status_text([SNAPSHOT])
    assert "  Late: Cortinas / Manufactura" in text
    assert "  This week: Mobiliario Mansa / Entrega" in text


def test_missing_module_is_said_plainly(client: TestClient) -> None:
    client.odoo.installed = False  # type: ignore[attr-defined]
    cid = start(client)
    last = say(client, cid, "estado")[-1]
    assert "Mansa Projects module (mansa_projects) isn't installed" in last["text"]
    assert "https://odoo" in last["text"]
    assert not client.odoo.calls  # type: ignore[attr-defined]


def test_potential_projects_then_set_up(client: TestClient) -> None:
    cid = start(client)
    last = say(client, cid, "órdenes")[-1]
    card = last["card"]
    assert card["type"] == "project_orders"
    assert [o["name"] for o in card["orders"]] == ["S01400", "S01401"]
    assert "1 confirmed with work on site" in last["text"]
    preview = press(client, cid, "preview_order", ["S01400"])[-1]
    assert preview["card"]["type"] == "project_preview" and preview["card"]["open"]
    done = press(client, cid, "confirm_project")[-1]
    assert "https://odoo/odoo/project/77" in done["text"]
