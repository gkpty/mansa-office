"""Google Sheets through a service account: read ranges, write cells.

The service account's key file stays on the server (``GOOGLE_SERVICE_ACCOUNT_FILE``)
and the sheet must be shared with its email as Editor.
"""

from __future__ import annotations

import asyncio
from typing import Any

import google.auth.transport.requests
import httpx
from google.oauth2 import service_account

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
API = "https://sheets.googleapis.com/v4/spreadsheets"


class SheetsClient:
    def __init__(self, key_file: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._credentials = service_account.Credentials.from_service_account_file(  # type: ignore[no-untyped-call]
            key_file, scopes=SCOPES
        )
        self._http = httpx.AsyncClient(timeout=60.0, transport=transport)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> SheetsClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def _headers(self) -> dict[str, str]:
        if not self._credentials.valid:
            # google-auth refreshes synchronously; keep it off the event loop.
            await asyncio.to_thread(
                self._credentials.refresh, google.auth.transport.requests.Request()
            )
        return {"Authorization": f"Bearer {self._credentials.token}"}

    async def get_ranges(self, sheet_id: str, ranges: list[str]) -> list[list[list[str]]]:
        """Values of several ranges in one call, as text, in the order asked."""
        response = await self._http.get(
            f"{API}/{sheet_id}/values:batchGet",
            params={"ranges": ranges, "valueRenderOption": "FORMATTED_VALUE"},
            headers=await self._headers(),
        )
        response.raise_for_status()
        return [r.get("values", []) for r in response.json().get("valueRanges", [])]

    async def write_cells(self, sheet_id: str, cells: list[tuple[str, str]]) -> int:
        """Write single cells, given as (A1 range, value). Returns how many changed."""
        if not cells:
            return 0
        body: dict[str, Any] = {
            "valueInputOption": "USER_ENTERED",
            "data": [{"range": a1, "values": [[value]]} for a1, value in cells],
        }
        response = await self._http.post(
            f"{API}/{sheet_id}/values:batchUpdate", json=body, headers=await self._headers()
        )
        response.raise_for_status()
        return int(response.json().get("totalUpdatedCells", 0))

    async def append_rows(self, sheet_id: str, tab: str, rows: list[list[str]]) -> int:
        """Add rows after the last row of a tab. Returns how many rows were added."""
        if not rows:
            return 0
        response = await self._http.post(
            f"{API}/{sheet_id}/values/'{tab}'!A1:append",
            params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
            json={"values": rows},
            headers=await self._headers(),
        )
        response.raise_for_status()
        return int(response.json().get("updates", {}).get("updatedRows", 0))
