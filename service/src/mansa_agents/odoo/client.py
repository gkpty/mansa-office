"""Client for Odoo's JSON-2 API (Odoo 19+).

Every call is POST /json/2/<model>/<method> with named arguments, and Odoo
runs each call in its own transaction: there is no way to group several calls.
Writes must therefore be safe to repeat (see docs/roadmap.md, "Writing safely").
"""

from __future__ import annotations

from typing import Any

import httpx

USER_AGENT = "mansa-agents/0.1"

Domain = list[Any]


class OdooError(Exception):
    """An error returned by Odoo, with the exception name it reported."""

    def __init__(self, status: int, name: str, message: str) -> None:
        super().__init__(f"{status} {name}: {message}")
        self.status = status
        self.name = name
        self.message = message


class OdooClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        database: str | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 30.0,
    ) -> None:
        if not base_url or not api_key:
            raise ValueError("Odoo URL and API key are required")
        headers = {
            "Authorization": f"bearer {api_key}",
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": USER_AGENT,
        }
        if database:
            headers["X-Odoo-Database"] = database
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"), headers=headers, timeout=timeout, transport=transport
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> OdooClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def call(
        self,
        model: str,
        method: str,
        *,
        ids: list[int] | None = None,
        context: dict[str, Any] | None = None,
        **params: Any,
    ) -> Any:
        body: dict[str, Any] = dict(params)
        if ids is not None:
            body["ids"] = ids
        if context:
            body["context"] = context
        response = await self._http.post(f"/json/2/{model}/{method}", json=body)
        if response.status_code >= 400:
            try:
                error = response.json()
                raise OdooError(
                    response.status_code, error.get("name", ""), error.get("message", "")
                )
            except ValueError:
                raise OdooError(response.status_code, "", response.text[:500]) from None
        return response.json()

    async def search_read(
        self,
        model: str,
        domain: Domain,
        fields: list[str],
        *,
        limit: int | None = None,
        order: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"domain": domain, "fields": fields}
        if limit is not None:
            params["limit"] = limit
        if order:
            params["order"] = order
        result: list[dict[str, Any]] = await self.call(model, "search_read", **params)
        return result

    async def model_exists(self, model: str) -> bool:
        """Whether a model is installed, since some (packagings) moved between versions."""
        found = await self.search_read("ir.model", [["model", "=", model]], ["id"], limit=1)
        return bool(found)
