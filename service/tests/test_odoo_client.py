import json

import httpx
import pytest

from mansa_agents.odoo.client import OdooClient, OdooError
from mansa_agents.odoo.lookups import OdooLookups


def make_client(handler):  # type: ignore[no-untyped-def]
    return OdooClient(
        "https://staging.example.com/",
        "key-123",
        "mansa-staging",
        transport=httpx.MockTransport(handler),
    )


async def test_calls_json2_with_named_arguments_and_headers() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(
            200, json=[{"id": 7, "display_name": "Ciso Bed", "default_code": "CB-01"}]
        )

    async with make_client(handler) as odoo:
        rows = await odoo.search_read(
            "product.product", [["default_code", "in", ["CB-01"]]], ["id"], limit=5
        )

    assert rows[0]["id"] == 7
    request = seen[0]
    assert request.method == "POST"
    assert request.url == "https://staging.example.com/json/2/product.product/search_read"
    assert request.headers["authorization"] == "bearer key-123"
    assert request.headers["x-odoo-database"] == "mansa-staging"
    assert json.loads(request.content) == {
        "domain": [["default_code", "in", ["CB-01"]]],
        "fields": ["id"],
        "limit": 5,
    }


async def test_odoo_errors_carry_name_and_message() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401, json={"name": "werkzeug.exceptions.Unauthorized", "message": "Invalid apikey"}
        )

    async with make_client(handler) as odoo:
        with pytest.raises(OdooError) as caught:
            await odoo.call("res.partner", "search", domain=[])
    assert caught.value.status == 401
    assert caught.value.message == "Invalid apikey"


async def test_products_by_reference_keys_by_sku() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {
                    "id": 1,
                    "display_name": "Flow Nightstand",
                    "default_code": "FN-01",
                    "categ_id": [5, "Muebles"],
                },
                {"id": 2, "display_name": "No ref", "default_code": False},
            ],
        )

    async with make_client(handler) as odoo:
        found = await OdooLookups(odoo).products_by_reference(["FN-01"])
    assert list(found) == ["FN-01"]
    assert found["FN-01"].category == "Muebles"


def test_requires_url_and_key() -> None:
    with pytest.raises(ValueError):
        OdooClient("", "")
