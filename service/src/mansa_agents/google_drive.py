"""Product photos from Google Drive, read through the service account.

The layout is the asset pipeline's: ``products/<supplier>/<sku>/photos/``, where
``photos`` holds the finished photos (the pipeline keeps originals in ``og-photos``).
The products folder must be shared with the service account (Viewer is enough),
and the Drive API must be enabled in the service account's Google Cloud project.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import google.auth.transport.requests
import httpx
from google.oauth2 import service_account

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
API = "https://www.googleapis.com/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"
PHOTOS_SUBDIR = "photos"
# Odoo resizes what it gets; anything bigger than this is not a product photo.
MAX_PHOTO_BYTES = 20 * 1024 * 1024


@dataclass(frozen=True)
class Photo:
    file_id: str
    name: str
    mime_type: str
    folder: str  # where it was found, for messages: "products/S4/<sku>/photos"


class DriveError(RuntimeError):
    pass


class DriveClient:
    def __init__(self, key_file: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._credentials = service_account.Credentials.from_service_account_file(  # type: ignore[no-untyped-call]
            key_file, scopes=SCOPES
        )
        self._http = httpx.AsyncClient(timeout=60.0, transport=transport)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> DriveClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def _headers(self) -> dict[str, str]:
        if not self._credentials.valid:
            await asyncio.to_thread(
                self._credentials.refresh, google.auth.transport.requests.Request()
            )
        return {"Authorization": f"Bearer {self._credentials.token}"}

    async def children(
        self, folder_id: str, *, folders: bool | None = None
    ) -> list[dict[str, Any]]:
        """A folder's children sorted by name; only folders, only files, or both."""
        q = f"'{folder_id}' in parents and trashed = false"
        if folders is True:
            q += f" and mimeType = '{FOLDER}'"
        elif folders is False:
            q += f" and mimeType != '{FOLDER}'"
        found: list[dict[str, Any]] = []
        token: str | None = None
        while True:
            params: dict[str, Any] = {
                "q": q,
                "fields": "nextPageToken, files(id, name, mimeType, size)",
                "orderBy": "name",
                "pageSize": 1000,
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            }
            if token:
                params["pageToken"] = token
            response = await self._http.get(API, params=params, headers=await self._headers())
            _raise_for(response)
            body = response.json()
            found.extend(body.get("files", []))
            token = body.get("nextPageToken")
            if not token:
                return found

    @property
    def account(self) -> str:
        """The service account's email: what folders must be shared with."""
        return str(self._credentials.service_account_email)

    async def can_open(self, file_id: str) -> bool:
        """False when Drive does not show the file to us: not shared, or gone."""
        response = await self._http.get(
            f"{API}/{file_id}",
            params={"fields": "id", "supportsAllDrives": "true"},
            headers=await self._headers(),
        )
        if response.status_code == 404:
            return False
        _raise_for(response)
        return True

    async def download(self, file_id: str) -> bytes:
        response = await self._http.get(
            f"{API}/{file_id}",
            params={"alt": "media", "supportsAllDrives": "true"},
            headers=await self._headers(),
        )
        _raise_for(response)
        return response.content


def _raise_for(response: httpx.Response) -> None:
    if response.is_success:
        return
    try:
        reason = response.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        reason = response.text[:200]
    raise DriveError(f"Google Drive answered {response.status_code}: {reason}")


class ProductPhotos:
    """Finds a SKU's first photo under the products folder.

    A SKU without a photo gets the reason instead, as text, so Gabriel knows
    what to fix in Drive. A products folder the service account cannot open
    raises DriveError: every SKU would look photo-less, which is misleading.
    """

    def __init__(self, drive: DriveClient, products_folder_id: str) -> None:
        self._drive = drive
        self._root = products_folder_id
        self._suppliers: dict[str, str] | None = None
        self._skus: dict[str, dict[str, str]] = {}

    async def _check_root(self) -> None:
        if not await self._drive.can_open(self._root):
            raise DriveError(
                "the products folder is not shared with Pablo's Google account "
                f"({self._drive.account}). Share it as Viewer and ask again."
            )

    async def _supplier_folder(self, supplier: str) -> str | None:
        if self._suppliers is None:
            await self._check_root()
            self._suppliers = {
                f["name"].strip().lower(): f["id"]
                for f in await self._drive.children(self._root, folders=True)
            }
        return self._suppliers.get(supplier.strip().lower())

    async def first_photo(self, supplier: str, sku: str) -> Photo | str:
        supplier_id = await self._supplier_folder(supplier)
        if supplier_id is None:
            return f"no {supplier} folder in products"
        if supplier_id not in self._skus:
            self._skus[supplier_id] = {
                f["name"].strip(): f["id"]
                for f in await self._drive.children(supplier_id, folders=True)
            }
        sku_id = self._skus[supplier_id].get(sku)
        if sku_id is None:
            return f"no folder named {sku} in products/{supplier}"
        subdirs = {f["name"]: f["id"] for f in await self._drive.children(sku_id, folders=True)}
        photos_id = subdirs.get(PHOTOS_SUBDIR)
        where = f"products/{supplier}/{sku}/{PHOTOS_SUBDIR}"
        if photos_id is None:
            return f"no {PHOTOS_SUBDIR} folder in products/{supplier}/{sku}"
        files = await self._drive.children(photos_id, folders=False)
        for f in files:
            if (
                f.get("mimeType", "").startswith("image/")
                and int(f.get("size") or 0) <= MAX_PHOTO_BYTES
            ):
                return Photo(f["id"], f["name"], f["mimeType"], where)
        return f"no image in {where}" + (f" ({len(files)} other file(s))" if files else "")

    async def first_photos(self, supplier: str, skus: Iterable[str]) -> dict[str, Photo | str]:
        found: dict[str, Photo | str] = {}
        for sku in skus:  # in turn: the supplier's folder list is read once and reused
            found[sku] = await self.first_photo(supplier, sku)
        return found

    async def download(self, photo: Photo) -> bytes:
        return await self._drive.download(photo.file_id)
