"""Pablo's conversation over the API, with a fake sheet and Odoo behind it."""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from mansa_agents.purchasing import order_chat
from mansa_agents.purchasing.purchasing_sheet import PurchasingSheet, column_letter
from mansa_agents.settings import get_settings

from .fake_odoo import FakeOdoo

FIXTURE = Path(__file__).parent / "fixtures" / "pma_order_3" / "sheet_rows.json"
HEADERS = {"X-Office-Secret": "s3cret"}


class FakeSheets:
    """The purchasing sheet's tabs as lists of rows, with writes recorded."""

    def __init__(self) -> None:
        d = json.loads(FIXTURE.read_text())
        self.products = [d["products"]["header"]] + [[] for _ in range(694)] + d["products"]["rows"]
        self.multibox = [d["multibox"]["header"], *d["multibox"]["rows"]]
        self.suppliers = [["Company ID", "Name", "Company Name"], ["S4", "PMA", "PMA INDUSTRIER"]]
        self.written: list[tuple[str, str]] = []
        self.upholstery = [["sku", "Supplier", "name", "Supplier Ref", "type"]]

    async def get_ranges(self, sheet_id: str, ranges: list[str]) -> list[list[list[str]]]:
        tabs = {
            "products": self.products,
            "multibox products": self.multibox,
            "suppliers": self.suppliers,
            "upholstery": self.upholstery,
        }
        return [tabs[re.match(r"'([^']+)'", r).group(1)] for r in ranges]  # type: ignore[union-attr]

    async def append_rows(self, sheet_id: str, tab: str, rows: list[list[str]]) -> int:
        {"suppliers": self.suppliers, "upholstery": self.upholstery}[tab].extend(rows)
        return len(rows)

    async def write_cells(self, sheet_id: str, cells: list[tuple[str, str]]) -> int:
        self.written += cells
        tabs = {"products": self.products, "upholstery": self.upholstery}
        for a1, value in cells:
            m = re.fullmatch(r"'([^']+)'!([A-Z]+)(\d+)", a1)
            assert m
            column = 0
            for ch in m.group(2):
                column = column * 26 + ord(ch) - 64
            row = tabs[m.group(1)][int(m.group(3)) - 1]
            row.extend([""] * (column - len(row)))
            row[column - 1] = value
        return len(cells)


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("OFFICE_SHARED_SECRET", "s3cret")
    get_settings.cache_clear()
    from mansa_agents import main

    sheets = FakeSheets()

    @asynccontextmanager
    async def tools(settings: Any) -> AsyncIterator[order_chat.Tools]:
        async def odoo() -> FakeOdoo:
            return FakeOdoo()

        yield order_chat.Tools(None, "test", PurchasingSheet(sheets, "sheet"), odoo, "https://odoo")  # type: ignore[arg-type]

    monkeypatch.setattr(main, "_tools", tools)
    with TestClient(main.app) as test_client:
        test_client.sheets = sheets  # type: ignore[attr-defined]
        yield test_client
    get_settings.cache_clear()


def test_column_letters() -> None:
    assert [column_letter(i) for i in (0, 25, 26, 51, 52)] == ["A", "Z", "AA", "AZ", "BA"]


def test_conversations_need_the_shared_secret(client: TestClient) -> None:
    assert client.post("/conversations", data={"agent": "purchasing"}).status_code == 401


def test_pablo_asks_for_the_files_once_he_knows_the_supplier(client: TestClient) -> None:
    started = client.post("/conversations", data={"agent": "purchasing"}, headers=HEADERS).json()
    assert started["stage"] == "start" and "Pablo" in started["messages"][0]["text"]

    cid = started["id"]
    sent = client.post(
        f"/conversations/{cid}/messages", data={"text": "an order please"}, headers=HEADERS
    )
    assert sent.status_code == 202
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert after["stage"] == "start" and "Which supplier" in after["messages"][-1]["text"]

    client.post(
        f"/conversations/{cid}/messages",
        data={"text": "hey pablo i want to upload a new order for supplier S4 into odoo"},
        headers=HEADERS,
    )
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert after["stage"] == "awaiting_files" and not after["busy"]
    assert "proforma invoice" in after["messages"][-1]["text"]
    assert [m["from"] for m in after["messages"]] == ["agent", "you", "agent", "you", "agent"]


def test_files_must_be_pdf_excel_or_jpeg(client: TestClient) -> None:
    cid = client.post("/conversations", data={"agent": "purchasing"}, headers=HEADERS).json()["id"]
    response = client.post(
        f"/conversations/{cid}/messages",
        files={"files": ("notes.txt", b"hello", "text/plain")},
        headers=HEADERS,
    )
    assert response.status_code == 415


def test_a_failing_turn_is_reported_in_the_conversation(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    async def boom(*args: Any) -> list[dict[str, Any]]:
        raise RuntimeError("Claude is unreachable")

    monkeypatch.setattr(order_chat, "on_files", boom)
    cid = client.post("/conversations", data={"agent": "purchasing"}, headers=HEADERS).json()["id"]
    client.post(f"/conversations/{cid}/messages", data={"text": "S4"}, headers=HEADERS)
    client.post(
        f"/conversations/{cid}/messages",
        files={"files": ("PI.pdf", b"%PDF-1.4", "application/pdf")},
        headers=HEADERS,
    )
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert not after["busy"]
    assert after["messages"][-2]["files"] == ["PI.pdf"]
    assert "Claude is unreachable" in after["messages"][-1]["text"]


def test_accepted_fixes_are_written_and_the_odoo_plan_follows(
    client: TestClient, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    async def no_typos(*args: Any, **kwargs: Any) -> list[Any]:
        return []

    monkeypatch.setattr(order_chat, "find_typos", no_typos)
    sheets: FakeSheets = client.sheets  # type: ignore[attr-defined]
    # The yellow Shibuya as it was: the pink one's barcode.
    header = sheets.products[0]
    ylw = next(r for r in sheets.products if r and r[0] == "lchr-shibuya-stl-brwn-lthr-nord-ylw")
    ylw[header.index("barcode")] = "LCSHSTBRLTNRPN"

    cid = client.post("/conversations", data={"agent": "purchasing"}, headers=HEADERS).json()["id"]
    client.post(f"/conversations/{cid}/messages", data={"text": "S4"}, headers=HEADERS)
    pi = Path(__file__).parent / "fixtures" / "pma_order_3" / "proforma_invoice.json"
    from mansa_agents.claude.schemas import PurchaseOrderExtraction

    async def read_pi(
        state: dict[str, Any], files: Any, tools: Any, *_: Any
    ) -> list[dict[str, Any]]:
        state["documents"] = [
            {
                "filename": "PI.pdf",
                "extraction": PurchaseOrderExtraction.model_validate_json(
                    pi.read_text()
                ).model_dump(mode="json"),
            }
        ]
        return await order_chat.check_order(state, tools)

    monkeypatch.setattr(order_chat, "on_files", read_pi)
    client.post(
        f"/conversations/{cid}/messages",
        files={"files": ("PI.pdf", b"%PDF-1.4", "application/pdf")},
        headers=HEADERS,
    )
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert after["stage"] == "sheet_review"
    card = after["messages"][-1]["card"]
    barcode = next(i for i in card["items"] if i["rule"] == "duplicate_barcode")
    assert barcode["proposed"] == "LCSHSTBRLTNRYL"

    # Accept only the barcode fix; the Cabo price questions are left as they are.
    client.post(
        f"/conversations/{cid}/actions",
        json={"type": "apply_fixes", "accepted": [barcode["id"]]},
        headers=HEADERS,
    )
    letter = column_letter(header.index("barcode"))
    assert sheets.written == [(f"'products'!{letter}705", "LCSHSTBRLTNRYL")]
    assert ylw[header.index("barcode")] == "LCSHSTBRLTNRYL"

    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    # The rejected price fixes are not asked again, so Pablo moves on to Odoo.
    # Only questions are left (this small sheet has few "tables" and "bed" rows), so
    # Pablo waits for Continue.
    assert after["stage"] == "sheet_review"
    assert all(i["question"] for i in after["messages"][-1]["card"]["items"])
    client.post(f"/conversations/{cid}/actions", json={"type": "continue"}, headers=HEADERS)
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert after["stage"] == "odoo_review"
    assert after["messages"][-1]["card"]["type"] == "odoo_plan"
    closed = [m["card"] for m in after["messages"] if m["card"] and m["card"]["type"] == "fixes"]
    assert not any(card["open"] for card in closed)


def test_materials_step_from_documents_to_the_odoo_plan(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from mansa_agents.claude.materials import MaterialDocument, MaterialMatching, MaterialsReply
    from mansa_agents.claude.schemas import PurchaseOrderExtraction
    from mansa_agents.purchasing import materials_chat

    fixtures = Path(__file__).parent / "fixtures" / "pma_order_3"
    saved = json.loads((fixtures / "materials.json").read_text())

    async def no_typos(*args: Any, **kwargs: Any) -> list[Any]:
        return []

    async def read_pi(
        state: dict[str, Any], files: Any, tools: Any, *_: Any
    ) -> list[dict[str, Any]]:
        if state.get("stage") in order_chat.MATERIAL_STAGES:
            return await materials_chat.on_files(state, files, tools, *_)
        pi = PurchaseOrderExtraction.model_validate_json(
            (fixtures / "proforma_invoice.json").read_text()
        )
        state["documents"] = [{"filename": "PI.pdf", "extraction": pi.model_dump(mode="json")}]
        return await order_chat.check_order(state, tools)

    async def read_doc(*args: Any, filename: str, **kwargs: Any) -> MaterialDocument:
        return MaterialDocument.model_validate(
            next(d["document"] for d in saved["docs"] if d["filename"] == filename)
        )

    notes: list[list[str]] = []

    async def match(*args: Any, context: dict[str, Any], **kwargs: Any) -> MaterialMatching:
        notes.append(context["gabriels_notes"])
        return MaterialMatching.model_validate(saved["matching"])

    monkeypatch.setattr(order_chat, "find_typos", no_typos)
    monkeypatch.setattr(order_chat, "on_files", read_pi)
    monkeypatch.setattr(materials_chat, "read_material_document", read_doc)
    monkeypatch.setattr(materials_chat, "match_materials", match)

    async def reply(*args: Any, context: dict[str, Any], **kwargs: Any) -> MaterialsReply:
        said = context["message"]
        if "upholstery" in said:
            return MaterialsReply(intent="check_sheet", note=None, reply="Checking it.")
        if "renewed" in said:
            return MaterialsReply(intent="retry", note=None, reply="Trying Odoo again.")
        return MaterialsReply(intent="correction", note=said, reply="Noted, matching again.")

    monkeypatch.setattr(materials_chat, "reply_to_gabriel", reply)
    monkeypatch.setattr(materials_chat, "file_content", lambda kind, data: "")

    def act(cid: str, **action: Any) -> dict[str, Any]:
        client.post(f"/conversations/{cid}/actions", json=action, headers=HEADERS)
        return client.get(f"/conversations/{cid}", headers=HEADERS).json()

    cid = client.post("/conversations", data={"agent": "purchasing"}, headers=HEADERS).json()["id"]
    client.post(f"/conversations/{cid}/messages", data={"text": "S4"}, headers=HEADERS)
    pdf = ("PI.pdf", b"%PDF-1.4", "application/pdf")
    client.post(f"/conversations/{cid}/messages", files={"files": pdf}, headers=HEADERS)
    act(cid, type="continue")
    after = act(cid, type="confirm_odoo")
    assert after["stage"] == "external_materials"
    assert "consumption list" in after["messages"][-1]["text"]

    files = [("files", (d["filename"], b"%PDF-1.4", "application/pdf")) for d in saved["docs"]]
    client.post(
        f"/conversations/{cid}/messages",
        data={"text": "the Haining fabric went to PMA"},
        files=files,
        headers=HEADERS,
    )
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert after["stage"] == "materials_review"
    card = after["messages"][-1]["card"]
    assert card["type"] == "materials" and card["open"]
    print(
        "CARD",
        [(p["sku"], p["material_cost"], p["total"]) for p in card["products"]],
        card["problems"],
    )
    assert notes[-1] == ["the Haining fabric went to PMA"]

    # A correction in words: matched again with it, the old card closed.
    client.post(
        f"/conversations/{cid}/messages", data={"text": "46055 is the pink"}, headers=HEADERS
    )
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert notes[-1][-1] == "46055 is the pink"
    open_cards = [m["card"] for m in after["messages"] if m["card"] and m["card"]["open"]]
    assert [c["type"] for c in open_cards] == ["materials"]

    question = open_cards[0]["questions"][0]
    after = act(
        cid,
        type="materials_answer",
        answers=[{"question": question, "answer": "no", "comment": "it is the yellow"}],
    )
    assert notes[-1][-1] == f"Q: {question} A: No. it is the yellow"
    said = [m for m in after["messages"] if m["from"] == "you"][-1]["text"]
    assert said == f"• {question} → No. it is the yellow"
    assert after["stage"] == "materials_review"

    # Asked in words to check the upholstery tab: a list of changes, then matched again.
    sheets: FakeSheets = client.sheets  # type: ignore[attr-defined]
    sheets.suppliers += [["SM2", "Elmo Sweden AB", "Elmo Sweden AB"]]
    sheets.upholstery += [["lthr-nord-pink", "S4", "Elmo Nordic Pink", "ELMONORDIC 46055", ""]]
    client.post(
        f"/conversations/{cid}/messages",
        data={"text": "dude the upholstery suppliers dont match the suppliers tab"},
        headers=HEADERS,
    )
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert after["messages"][-1]["text"].startswith("Checking it.")
    check = after["messages"][-1]["card"]
    changes = {(i["rule"], i["proposed"]) for i in check["items"]}
    assert ("upholstery_supplier", "SM2") in changes  # Elmo, not PMA
    assert ("upholstery_type", "leather") in changes
    assert ("upholstery_ref", "ELMONORDIC 44036") in changes  # as matched, the pink is 44036
    supplier_fix = next(i["id"] for i in check["items"] if i["rule"] == "upholstery_supplier")
    after = act(cid, type="apply_fixes", accepted=[supplier_fix])
    assert sheets.upholstery[1][1] == "SM2" and sheets.upholstery[1][3] == "ELMONORDIC 46055"
    assert after["stage"] == "materials_review"
    assert after["messages"][-1]["card"]["type"] == "materials"

    after = act(cid, type="materials_confirm", accepted=["hrnn-crml"])
    assert after["stage"] == "materials_sheet"
    items = after["messages"][-1]["card"]["items"]
    rules = {i["rule"] for i in items}
    assert {"new_supplier_row", "new_upholstery_row", "product_cost"} <= rules

    chosen = [i["id"] for i in items if i["rule"] in ("new_supplier_row", "new_upholstery_row")]
    real_plan = materials_chat.plan_materials

    async def key_rejected(*args: Any, **kwargs: Any) -> Any:
        raise RuntimeError("401 Invalid apikey")

    # Odoo refuses the key after the sheet is written: the sheet's result is kept.
    monkeypatch.setattr(materials_chat, "plan_materials", key_rejected)
    after = act(cid, type="apply_fixes", accepted=chosen)
    assert after["stage"] == "materials_sheet"
    assert after["messages"][-2]["text"].startswith("Wrote 0 cell(s) and added")
    assert "The sheet is done" in after["messages"][-1]["text"]
    # The key renewed, Gabriel says so in words: the plan comes, the sheet isn't redone.
    monkeypatch.setattr(materials_chat, "plan_materials", real_plan)
    client.post(
        f"/conversations/{cid}/messages", data={"text": "its been renewed"}, headers=HEADERS
    )
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    assert after["messages"][-2]["text"] == "Trying Odoo again."
    assert any(row[0] == "hrnn-crml" for row in sheets.upholstery[1:])
    assert any(row[0].startswith("SM") for row in sheets.suppliers[1:])
    assert after["stage"] == "materials_odoo"
    plan = after["messages"][-1]["card"]
    assert plan["type"] == "odoo_plan" and plan["action"] == "confirm_materials"


def test_reminders_are_posted_in_the_order_chat_once(client: TestClient, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import datetime as dt

    from mansa_agents import main
    from mansa_agents.db import Conversation

    async def no_odoo(settings: Any, state: dict[str, Any]) -> None:
        return None

    monkeypatch.setattr(main, "_refresh_order", no_odoo)
    cid = client.post("/conversations", data={"agent": "purchasing"}, headers=HEADERS).json()["id"]

    async def set_state() -> None:
        async with main.app.state.sessions() as session:
            c = await session.get(Conversation, cid)
            c.state = {
                "stage": "shipment",
                "po": {"id": 7, "name": "P00040", "state": "purchase", "created": "2026-12-01"},
                "shipment": {"eta": "2027-01-20", "containers": ["MSKU1234567"]},
            }
            await session.commit()

    portal = client.portal  # type: ignore[attr-defined]
    portal.call(set_state)
    assert portal.call(main.send_reminders, dt.date(2027, 1, 18)) == 1
    assert portal.call(main.send_reminders, dt.date(2027, 1, 18)) == 0
    after = client.get(f"/conversations/{cid}", headers=HEADERS).json()
    last = after["messages"][-1]["text"]
    assert last.startswith("Reminder: MSKU1234567 for P00040 arrives in two days")
