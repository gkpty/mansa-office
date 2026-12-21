"""Documents in another currency are converted at the rate on their date."""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from mansa_agents.claude.materials import MaterialMatching
from mansa_agents.exchange_rates import ExchangeRates, Rate, RateError, parse_day
from mansa_agents.purchasing.materials import docs_from_state, in_usd, review_materials

from .test_materials import order

FIXTURES = Path(__file__).parent / "fixtures" / "pma_order_3"


def rates_server(
    tables: dict[str, dict[str, float]], *, down: frozenset[str] = frozenset()
) -> httpx.AsyncClient:
    asked: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        if request.url.host in down:
            return httpx.Response(503)
        url = str(request.url)
        day = next(d for d in [*tables, "latest"] if d in url)
        return httpx.Response(
            200, json={"date": day if day != "latest" else "2026-12-18", "usd": tables[day]}
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    client.asked = asked  # type: ignore[attr-defined]
    return client


async def test_the_rate_is_the_one_for_the_document_date() -> None:
    http = rates_server({"2026-03-02": {"cny": 6.869, "vnd": 26170.8}, "latest": {"cny": 7.0}})
    rates = ExchangeRates(http)
    rate = await rates.per_usd("cny", dt.date(2026, 3, 2))
    assert rate == Rate("CNY", "2026-03-02", 6.869)
    assert rate.to_usd(68.69) == pytest.approx(10.0)
    await rates.per_usd("VND", dt.date(2026, 3, 2))
    assert len(http.asked) == 1  # one table per day  # type: ignore[attr-defined]
    # No date, or one not published yet: the latest rate.
    assert (await rates.per_usd("CNY", None)).day == "2026-12-18"
    assert (await rates.per_usd("CNY", dt.date.today() + dt.timedelta(days=3))).per_usd == 7.0
    with pytest.raises(RateError, match="no rate for XYZ"):
        await rates.per_usd("XYZ", dt.date(2026, 3, 2))


async def test_the_second_mirror_is_used_when_the_first_is_down() -> None:
    http = rates_server({"2026-03-02": {"cny": 6.869}}, down=frozenset({"cdn.jsdelivr.net"}))
    assert (await ExchangeRates(http).per_usd("CNY", dt.date(2026, 3, 2))).per_usd == 6.869


def test_dates() -> None:
    assert parse_day("2026-03-02") == dt.date(2026, 3, 2)
    assert parse_day("2026-03-02T10:00") == dt.date(2026, 3, 2)
    assert parse_day(None) is None and parse_day("March 2") is None


def cny_haining() -> list[dict[str, Any]]:
    """The Haining PI as if it had been priced in yuan (USD × 7)."""
    data = json.loads((FIXTURES / "materials.json").read_text())
    for item in data["docs"]:
        doc = item["document"]
        if doc.get("number") == "CZ26-0928":
            doc["currency"] = "CNY"
            for ln in doc["lines"]:
                ln["unit_price"] = ln["unit_price"] * 7 if ln["unit_price"] else None
                ln["line_total"] = ln["line_total"] * 7 if ln["line_total"] else None
            doc["total"] = doc["total"] * 7 if doc["total"] else None
    return data["docs"]


def test_a_document_in_yuan_is_costed_in_dollars() -> None:
    data = json.loads((FIXTURES / "materials.json").read_text())
    matching = MaterialMatching.model_validate(data["matching"])
    products, _ = order()
    in_dollars = review_materials(matching, docs_from_state(data["docs"]), products, factory="S4")

    docs = docs_from_state(cny_haining())
    held = review_materials(matching, docs, products, factory="S4")
    assert "CZ26-0928 is in CNY and I have no rate to USD for it yet." in held.problems
    assert "hrnn-crml" not in held.costing.fabrics

    converted = review_materials(
        matching, docs, products, factory="S4", rates={"CZ26-0928": Rate("CNY", "2026-03-02", 7.0)}
    )
    lounge = "lchr-abbe-crvr-oak-hrnn-crml"
    assert converted.costing.cost_of(lounge) == pytest.approx(
        in_dollars.costing.cost_of(lounge), abs=0.01
    )
    assert converted.conversions[0].startswith("CZ26-0928: 3,688.")
    assert "1 USD = 7.0000 CNY on 2026-03-02" in converted.conversions[0]


def test_a_rate_for_another_currency_is_not_used() -> None:
    docs = docs_from_state(cny_haining())
    out, conversions, problems = in_usd(docs, {"CZ26-0928": Rate("VND", "2026-03-02", 26000)})
    assert conversions == [] and len(out) == len(docs) - 1
    assert problems == ["CZ26-0928 is in CNY and I have no rate to USD for it yet."]


SCREENSHOT = "Screenshot 2026-12-18 at 2.31.10 AM.jpeg"  # as macOS names it


def shipping_screenshot() -> dict[str, Any]:
    return {
        "filename": SCREENSHOT,
        "document": {
            "kind": "shipping",
            "vendor": None,
            "number": None,
            "date": None,
            "currency": "CNY",
            "ship_to": None,
            "refers_to": [],
            "lines": [],
            "charges": [{"kind": "shipping", "description": "freight", "amount": 700.0}],
            "consumption": [],
            "total": 700.0,
            "notes": [],
        },
    }


async def test_a_screenshot_name_from_claude_matches_the_file() -> None:
    """Claude writes the screenshot's name with a plain space; it is still the file."""
    from mansa_agents.claude.materials import ChargeMatch, DocumentDate
    from mansa_agents.purchasing.materials_chat import _rates

    data = json.loads((FIXTURES / "materials.json").read_text())
    docs = docs_from_state([*data["docs"], shipping_screenshot()])
    matching = MaterialMatching.model_validate(data["matching"])
    plain = SCREENSHOT.replace(" ", " ")
    matching.charges = [ChargeMatch(document=plain, applies_to=["CZ26-0928"])]
    matching.dates = [DocumentDate(document=plain, date="2026-10-10")]

    http = rates_server({"2026-10-10": {"cny": 7.0}, "latest": {"cny": 6.5}})

    class Tools:
        rates = ExchangeRates(http)

    store: dict[str, Any] = {}
    rates, questions = await _rates(
        store,
        docs,
        Tools(),
        {d.document.replace(" ", " "): d.date for d in matching.dates},  # type: ignore[arg-type]
    )
    assert questions == []
    [rate] = rates.values()
    assert rate.day == "2026-10-10" and rate.per_usd == 7.0

    products, _ = order()
    review = review_materials(matching, docs, products, factory="S4", rates=rates)
    assert not any("Screenshot" in q for q in review.questions)
    # All of its 100 USD on the Haining order, none on Elmo's.
    assert review.charges["CZ26-0928"]["shipping"] == pytest.approx(100.0)
    assert review.charges["2026036385"]["shipping"] == pytest.approx(410.0)
