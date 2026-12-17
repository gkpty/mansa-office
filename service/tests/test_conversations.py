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

    async def get_ranges(self, sheet_id: str, ranges: list[str]) -> list[list[list[str]]]:
        return [self.products, self.multibox, self.suppliers]

    async def write_cells(self, sheet_id: str, cells: list[tuple[str, str]]) -> int:
        self.written += cells
        for a1, value in cells:
            m = re.fullmatch(r"'products'!([A-Z]+)(\d+)", a1)
            assert m
            column = 0
            for ch in m.group(1):
                column = column * 26 + ord(ch) - 64
            self.products[int(m.group(2)) - 1][column - 1] = value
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


def test_files_must_be_pdf_or_excel(client: TestClient) -> None:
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

    async def read_pi(state: dict[str, Any], files: Any, tools: Any) -> list[dict[str, Any]]:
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
